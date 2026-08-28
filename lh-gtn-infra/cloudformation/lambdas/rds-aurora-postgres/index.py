import boto3
import cfnresponse
import os
import logging
import json
import psycopg2
from psycopg2.extras import RealDictCursor
from botocore.client import Config
import traceback

logger = logging.getLogger()
logger.setLevel(logging.INFO)

region = os.environ['REGION']
db_secret = os.environ['DB_SECRET']
artifact_bucket = os.environ['ARTIFACT_BUCKET']
data_product_name = os.environ['DATA_PRODUCT_NAME']
gtn_app_user_secret = os.environ['GTN_APP_USER_SECRET']
gtn_reporting_secret = os.environ['GTN_REPORTING_SECRET']
enable_validations = os.environ['ENABLE_VALIDATIONS'].lower()

bootstrap_directory = f'{data_product_name}/rds-initialization-scripts/bootstrap'
validation_directory = f'{data_product_name}/rds-initialization-scripts/validations'

schema_role_script = 'lfs_gtn_all_app_schema_role_creations.sql'

bootstrap_scripts = [
    'lfs_gtn_all_non_dimension_table_sequences_bootstrap_ddl.sql',
    'lfs_gtn_all_dimension_tables_bootstrap_ddl.sql',
    'lfs_gtn_all_non_dimension_tables_bootstrap_ddl.sql',
    'lfs_gtn_all_dimension_tables_bootstrap_dml.sql',
    'lfs_gtn_summary_base_ddl_n_dml.sql',
    'lfs_gtn_all_views_bootstrap_ddl.sql',
    'lfs_gtn_all_procedures_bootstrap_ddl.sql',
    'lfs_gtn_all_grant_permissions_bootstrap_ddl.sql'
]
validation_script_file = 'lfs_gtn_database_validation_queries_results.txt'

config = Config(connect_timeout=5, retries={'max_attempts': 0})
s3 = boto3.client('s3', region_name=region, config=config)
secretsmanager = boto3.client('secretsmanager', region_name=region, config=config)

response_data = {}


def lambda_handler(event, context):

    try:
        logger.info('got context{}'.format(context))
        logger.info('got event{}'.format(event))

        if event['RequestType'] == 'Create':

            # NOTE: The secret lookups happen in the CREATE event because the secrets may already be deleted
            #       if this is a DELETE operation, resulting in a ResourceNotFoundException and cause the stack
            #       delete to fail.

            # Retrieve the gtn_app_user credentials from Secrets Manager
            gtn_app_user_secret_response = secretsmanager.get_secret_value(SecretId=gtn_app_user_secret)

            gtn_app_user_secret_string = gtn_app_user_secret_response['SecretString']
            gtn_app_user_secret_string_json = json.loads(gtn_app_user_secret_string)
            gtn_app_user_user = gtn_app_user_secret_string_json['username']
            gtn_app_user_pass = gtn_app_user_secret_string_json['password']

            # Retrieve the gtn_reporting credentials from Secrets Manager
            gtn_reporting_secret_response = secretsmanager.get_secret_value(SecretId=gtn_reporting_secret)
            gtn_reporting_secret_string = gtn_reporting_secret_response['SecretString']
            gtn_reporting_secret_string_json = json.loads(gtn_reporting_secret_string)
            gtn_reporting_pass = gtn_reporting_secret_string_json['password']

            # Retrieve the RDS master admin credentials and connection string details from Secrets Manager
            secret_response = secretsmanager.get_secret_value(SecretId=db_secret)
            secret_string = secret_response['SecretString']
            secret_string_json = json.loads(secret_string)

            admin_db_user = secret_string_json['username']
            admin_db_pass = secret_string_json['password']

            db_host = secret_string_json['host']
            db_port = secret_string_json['port']
            db_name = secret_string_json['dbname']

            logger.info(f'Database Host: {db_host}:{db_port}/{db_name}')

            # Set up the Postgres master admin account connection
            logger.info("Creating connection using admin credentials...")
            admin_connection = psycopg2.connect(
                dbname=db_name,
                user=admin_db_user,
                password=admin_db_pass,
                host=db_host,
                port=db_port
            )

            # Create gtn users and roles
            schema_role_creation_file = f'/tmp/{schema_role_script}'
            with open(schema_role_creation_file, 'wb') as file:

                logger.info(f'Processing schema role creation script {file.name} in bucket path {artifact_bucket}/{bootstrap_directory}...')

                s3.download_file(artifact_bucket, f'{bootstrap_directory}/{schema_role_script}', file.name)

                logger.info("Replacing password macros with actual master account password values...")
                schema_role_sql = open(schema_role_creation_file, "r").read()
                schema_role_sql_with_hydrated_passwords = schema_role_sql.replace("#gtnAppUserPassword#",
                    gtn_app_user_pass).replace("#gtnReportingPassword#", gtn_reporting_pass)

                #logger.info(schema_role_sql_with_hydrated_passwords)

                admin_cursor = admin_connection.cursor(cursor_factory=RealDictCursor)
                admin_cursor.execute(schema_role_sql_with_hydrated_passwords)

                admin_connection.commit()

                admin_cursor.close()
                admin_connection.close()

            # Set up the Postgres gtn_app_user account connection
            logger.info("Creating connection using gtn_app_user...")
            gtn_app_user_connection = psycopg2.connect(
                dbname=db_name,
                user=gtn_app_user_user,
                password=gtn_app_user_pass,
                host=db_host,
                port=db_port
            )

            # Start processing the bootstrap DDL scripts
            for file_name in bootstrap_scripts:
                with open(os.path.join("/tmp/", file_name), 'wb') as file:

                    logger.info(f'Processing bootstrap script {file.name} in bucket path {artifact_bucket}/{bootstrap_directory}...')
                    s3.download_file(artifact_bucket, f'{bootstrap_directory}/{file_name}', file.name)

                    logger.info(f'Running gtn_app_user script {file_name}...')
                    sql_script = open(f'/tmp/{file_name}', "r").read()

                    #logger.info(sql_script)

                    gtn_app_user_cursor = gtn_app_user_connection.cursor(cursor_factory=RealDictCursor)
                    gtn_app_user_cursor.execute(sql_script)
                    gtn_app_user_connection.commit()

                    gtn_app_user_cursor.close()

            # Start validating the database objects and records deployed above as ddl_scripts
            if enable_validations == 'true':
                with open(os.path.join("/tmp/", validation_script_file), 'wb') as file:
                    logger.info(f'Processing file {validation_script_file} in bucket path {artifact_bucket}/{validation_directory}...')
                    s3.download_file(artifact_bucket, f'{validation_directory}/{validation_script_file}', file.name)

                    failed_flag = False
                    for line in open(f'/tmp/{validation_script_file}'):
                        v_splitter_value = line.split('--')
                        query = v_splitter_value[0].strip()
                        exp_result = int(v_splitter_value[1].strip())

                        gtn_app_user_cursor = gtn_app_user_connection.cursor()
                        gtn_app_user_cursor.execute(query)
                        result = gtn_app_user_cursor.fetchall()
                        query_result = result[0][0]
                        logger.info(f'Query:{query}, expected result:{exp_result}, actual result:{query_result}...')
                        if query_result == exp_result:
                            logger.info('success')
                        else:
                            logger.info('failed')
                            failed_flag = True

                        gtn_app_user_cursor.close()

                    if failed_flag:
                        raise AssertionError('Database bootstrap validation failed')

            gtn_app_user_connection.close()

        cfnresponse.send(event, context, cfnresponse.SUCCESS, response_data)

    except Exception as e:
        logger.error(e)
        logger.error(traceback.print_exc())
        cfnresponse.send(event, context, cfnresponse.FAILED, response_data)
