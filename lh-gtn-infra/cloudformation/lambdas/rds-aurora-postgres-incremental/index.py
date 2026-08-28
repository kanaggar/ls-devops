import boto3
import os
import logging
import json
import psycopg2
from psycopg2.extras import RealDictCursor
import traceback

logger = logging.getLogger()
logger.setLevel(logging.INFO)

region = os.environ['REGION']
artifact_bucket = os.environ['ARTIFACT_BUCKET']
data_product_name = os.environ['DATA_PRODUCT_NAME']
aurora_master_secret = os.environ['MASTER_SECRET']
gtn_app_user_secret = os.environ['GTN_APP_USER_SECRET']

incremental_directory = f'{data_product_name}/rds-initialization-scripts/incremental'
validation_directory = f'{data_product_name}/rds-initialization-scripts/validations'
sequence_file_name = 'deployment_sequence.txt'

s3 = boto3.client('s3', region_name=region)
codepipeline = boto3.client('codepipeline')
secretsmanager = boto3.client('secretsmanager', region_name=region)

def lambda_handler(event, context):

    try:
        logger.info('got context{}'.format(context))
        logger.info('got event{}'.format(event))

        deployment_type = os.environ['DEPLOYMENT_TYPE']

        if 'CodePipeline.job' in event:
            user_parameters = event.get('CodePipeline.job', {}).get('data', {}).get('actionConfiguration', {}).get('configuration', {}).get('UserParameters', {})
            json_object = json.loads(user_parameters)
            logger.info(json_object)
            deployment_type = json_object.get('DEPLOYMENT_TYPE',{})
            logger.info(f'Setting deployment_type to {deployment_type}')

        # Retrieve the gtn_app_user credentials from Secrets Manager
        gtn_app_user_secret_response = secretsmanager.get_secret_value(SecretId=gtn_app_user_secret)
        gtn_app_user_secret_string = gtn_app_user_secret_response['SecretString']
        gtn_app_user_secret_string_json = json.loads(gtn_app_user_secret_string)
        gtn_app_user_user = gtn_app_user_secret_string_json['username']
        gtn_app_user_pass = gtn_app_user_secret_string_json['password']

        # Retrieve the RDS master admin credentials and connection string details from Secrets Manager
        secret_response = secretsmanager.get_secret_value(SecretId=aurora_master_secret)
        secret_string = secret_response['SecretString']
        secret_string_json = json.loads(secret_string)

        db_host = secret_string_json['host']
        db_port = secret_string_json['port']
        db_name = secret_string_json['dbname']

        logger.info(f'Database Host: {db_host}:{db_port}/{db_name}')

        parsed_sequence = parse_sequence_file(artifact_bucket, f'{incremental_directory}/{sequence_file_name}', deployment_type)
        deployment_files = parsed_sequence['files']
        validation_script_file = parsed_sequence['validation_file']

        logger.info("Creating connection using gtn_app_user credentials...")
        gtn_app_user_connection = psycopg2.connect(
            dbname=db_name,
            user=gtn_app_user_user,
            password=gtn_app_user_pass,
            host=db_host,
            port=db_port
        )

        logger.info("Processing incremental database deployment...")
        for file_name in deployment_files:

            tmp_file_name = f'/tmp/{file_name}'
            s3.download_file(artifact_bucket, f'{incremental_directory}/{sequence_file_name}', tmp_file_name)
            with open(tmp_file_name, 'r') as file:

                logger.info(f'Processing incremental script {file_name}...')
                s3.download_file(artifact_bucket, f'{incremental_directory}/{file_name}', file.name)

                logger.info(f'Executing incremental script {file_name}...')
                sql_script = open(f'/tmp/{file_name}', "r").read()
                logger.info(sql_script)

                gtn_app_user_cursor = gtn_app_user_connection.cursor(cursor_factory = RealDictCursor)
                gtn_app_user_cursor.execute(sql_script)
                gtn_app_user_connection.commit()

                gtn_app_user_cursor.close()

        # Start validating the database objects and records deployed above as ddl_scripts
        with open(os.path.join("/tmp/", validation_script_file), 'wb') as file:
            logger.info(f'Processing file {incremental_directory}/{validation_script_file}...')
            s3.download_file(artifact_bucket, f'{incremental_directory}/{validation_script_file}', file.name)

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
                raise AssertionError('Database incremental validation failed')

        response = {}
        if 'CodePipeline.job' in event:
            response = codepipeline.put_job_success_result(
                jobId = event['CodePipeline.job']['id']
            )

        return response

    except Exception as e:
        logger.error(e)
        logger.error(traceback.print_exc())
        if 'CodePipeline.job' in event:
            return codepipeline.put_job_failure_result(
                jobId = event['CodePipeline.job']['id'],
                failureDetails = {
                    'type': 'JobFailed',
                    'message': f'{e}',
                    'externalExecutionId': 'string'
                })
        raise e


def parse_sequence_file(bucket, key, target_deployment_type):

    # TYPE|FILE_NAME
    # DEPLOYMENT|lfs_gtn_changes_incremental_v1.sql
    # DEPLOYMENT|lfs_gtn_reload_gts_flow_one-off.sql
    # DEPLOYMENT_VALIDATION|lfs_gtn_incr_validation_v1.txt
    # REVERSE_DEPLOYMENT|lfs_gtn_changes_incremental_v1_REVERSE.sql
    # REVERSE_DEPLOYMENT_VALIDATION|lfs_gtn_incr_validation_v1_REVERSE.txt

    logger.info(sequence_file_name)
    logger.info("parsing sequence file: {sequence_file_name}")

    tmp_sequence_file = f'/tmp/{sequence_file_name}'

    logger.info(f'downloading sequence file {key} from bucket {bucket} to {tmp_sequence_file}')

    s3.download_file(bucket, key, tmp_sequence_file)

    line_num = 0
    files = []
    validation_file = ''
    with open(tmp_sequence_file, 'r') as file:
        for line in open(file.name):

            # Skip the header
            if line_num == 0:
                line_num += 1
                continue

            logger.info(line)

            splitter = line.split('|')
            deployment_type = splitter[0].strip()
            deployment_file = splitter[1].strip()

            if deployment_type == target_deployment_type:
                files.append(deployment_file)
            
            if target_deployment_type == 'DEPLOYMENT' and deployment_type == 'DEPLOYMENT_VALIDATION':
                validation_file = deployment_file

            if target_deployment_type == 'REVERSE_DEPLOYMENT' and deployment_type == 'REVERSE_DEPLOYMENT_VALIDATION':
                validation_file = deployment_file

            # line_num += 1

    return {
        'files': files,
        'validation_file': validation_file
    }
