import sys
import psycopg2
from awsglue.utils import getResolvedOptions
import datetime
import logging
import boto3
import utility_modules
import time
from botocore.exceptions import ClientError

args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'SSM_PARAMETER_NAME','TABLE_TO_COMPARE', 'SYSTEM_NAME'])

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

s3 = boto3.client('s3')

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

business_system_name = args['SYSTEM_NAME']

dwh_table_columns = []
lh_table_columns = []
v_config_key = ''

def get_running_job_id(job_name):
    session = boto3.session.Session()
    glue_client = session.client('glue')
    try:
        response = glue_client.get_job_runs(JobName=job_name)
        for res in response['JobRuns']:
            print("Job Run id is:" + res.get("Id"))
            print("status is:" + res.get("JobRunState"))
            if res.get("JobRunState") == "RUNNING":
                return res.get("Id")
        else:
            return None
    except Exception as e:
        raise Exception("Unexpected error in get_status_of_job_all_runs: {}".format(e))


def execute_job(config_key):
    global dwh_table_columns, lh_table_columns, v_config_key
    dwh_table_columns = []
    lh_table_columns = []
    v_config_key = config_key

    AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(args['ENV'])

    response = utility_modules.scan_dynamo_config_by_key(v_config_key)

    response_code = response['ResponseMetadata']['HTTPStatusCode']
    if response_code != 200:
        raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))

    config_records = response['Items']
    if len(config_records) != 1:
        raise ValueError("scan_dynamo_config_by_key has either fetched zero configurations or more than one config records, config_records={}".format(config_records))

    config_record = config_records[0]

    for v_table_to_compare in args['TABLE_TO_COMPARE'].split(","):
        print("table_to_compare=", v_table_to_compare)
        try:
            execute_job_v1(config_record, v_table_to_compare.strip(), AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV)
        except Exception as exception:
            print(f"error encountered for table {v_table_to_compare}: {exception}")


def execute_job_v1(config_record, v_table_to_compare, AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV):
    v_env = args['ENV'].lower().strip()
    job_name = args['JOB_NAME']

    logger.info(f"args = {args}")

    job_run_id = get_running_job_id(job_name)

    app_name = config_record['app_name']
    v_dwh_schema = config_record['dwh_schema']
    v_lh_schema = config_record['lh_schema']
    filename = config_record['filename']
    bucket_name = config_record['bucket_name'].format(AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME, ENV=ENV)
    columns_to_exclude = config_record['data_check_columns_to_exclude'].split(',')
    columns_to_exclude = [f'"{cols}"' for cols in columns_to_exclude]

    redshift_secret_name = config_record["redshift_secret_name"].format(ENV=ENV)
    redshift_region_name = config_record["redshift_secret_region_name"].format(AWS_REGION_NAME=AWS_REGION_NAME)
    logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))
    username, password = utility_modules.get_secret(redshift_secret_name)
    logger.info("{app_name}: Starting SSM Fetch".format(app_name=app_name))
    ssm_client = boto3.client('ssm')
    v_ssm_parameter_name = args['SSM_PARAMETER_NAME']
    response = ssm_client.get_parameter(
        Name=v_ssm_parameter_name,
        WithDecryption=False  # Set to True if the parameter is encrypted
    )
    # Extract the value from the response
    parameter_value = response['Parameter']['Value']
    # Remove the prefix
    connection_info = parameter_value.replace("jdbc:redshift://", "")
    # Split remaining string into host, port, and database
    host_port_database = connection_info.split("/")

    # Extract host and port
    host_port = host_port_database[0].split(":")
    host = host_port[0]
    port = int(host_port[1])

    # Extract database
    dbname = host_port_database[1]

    logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))

    current_time_in_millis = round(time.time() * 1000)
    current_datetime = str(datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))

    execution_log_item_id = f'{v_config_key}_{current_time_in_millis}'
    execution_log_item = {
        'ID-Key': execution_log_item_id,
        'job_status': 'STARTED',
        'glue_db_compare_job_id': job_name,
        'glue_db_compare_job_run_id': job_run_id,
        'process_start_time': str(datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
        'process_end_time': '',
        'error_message': '',
        'row_count_check': 'Pending',
        'schema_check': 'Pending',
        'data_check': 'Pending',
        'raw_ingest_start_time': current_datetime  # raw_ingest_start_time is needed because process log table in dynamodb has this as sort-key
    }

    utility_modules.process_log_insertion(execution_log_item)

    v_error = ''
    conn = None
    try:
        conn = psycopg2.connect(host=host, port=port, database=dbname, user=username, password=password)
    except Exception as e:
        raise RuntimeError(f"Could not get redshift connection for secret name {redshift_secret_name}")

    ret = -1
    error_message = ''
    try:
        if conn is not None:
            # check for row-count
            ret = compare_row_counts(conn, v_table_to_compare, app_name, job_run_id, v_dwh_schema, v_lh_schema)
            execution_log_update = {
                'ID-Key': execution_log_item_id,
                'raw_ingest_start_time': current_datetime,
                'job_status': 'IN-PROGRESS',
                'row_count_check': 'done'
            }
            utility_modules.update_execution_log_for_table_compare(execution_log_update)
            if ret != 0:
                logger.error(f"{app_name} : Row count check failed")
                error_message = 'Row count check failed'

            # check for schema
            ret = compare_schema(conn, v_table_to_compare, app_name, job_run_id, v_dwh_schema, v_lh_schema)
            execution_log_update = {
                'ID-Key': execution_log_item_id,
                'raw_ingest_start_time': current_datetime,
                'job_status': 'IN-PROGRESS',
                'schema_check': 'done'
            }
            utility_modules.update_execution_log_for_table_compare(execution_log_update)
            if ret != 0:
                logger.error(f"{app_name} : Schema check failed")
                error_message = 'Schema check failed'

            # check for data
            ret = compare_data(conn, v_table_to_compare, app_name, job_run_id, v_dwh_schema, v_lh_schema, columns_to_exclude)
            execution_log_update = {
                'ID-Key': execution_log_item_id,
                'raw_ingest_start_time': current_datetime,
                'job_status': 'IN_PROGRESS',
                'data_check': 'done'
            }
            utility_modules.update_execution_log_for_table_compare(execution_log_update)
            if ret != 0:
                logger.error(f"{app_name} : Data check failed")
                error_message = 'Data check failed'

            # update the final job completion status
            execution_log_update = {
                'ID-Key': execution_log_item_id,
                'raw_ingest_start_time': current_datetime,
                'job_status': 'COMPLETED',
                'process_end_time': str(datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
                'table_comparison_status': 'failed' if ret != 0 else 'passed',
                'error_message': error_message
            }
            utility_modules.update_execution_log_for_table_compare(execution_log_update)

            conn.commit()
            conn.close()
    except Exception as e:
        print(e)
        v_error = str(e)
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name, v_error=v_error))

    v_error_short = ''
    if len(v_error) > 500:
        try:
            v_error_short = v_error.split("Caused by:")[1].split("at ")[0]
        except Exception as e1:
            logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name, e=e1))
            try:
                v_error_short = v_error.split("Trace:")[1].split("Exception:")[1]
            except Exception as e2:
                logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name, e=e1))
                v_error_short = v_error[:500]
    else:
        v_error_short = v_error

    notification_update_items = {
        'ID-Key': v_config_key,
        'job_name': job_name,
        'table_to_compare': v_table_to_compare,
        'table_comparison_status': 'failed' if ret != 0 else 'passed',
        'job_id': job_run_id,
        'error_message': error_message
    }
    if v_error != "":
        utility_modules.message_content(execution_log_item, v_error_short, 'DW_LH_TABLE_COMPARE', v_env)
        raise RuntimeError("{app_name}: has failed with errors: {v_error}".format(app_name=app_name, v_error=v_error))

    if ret != 0:
        logger.error(f"{app_name} : Table comparison failed because {error_message}")
        try:
            existing_data = s3.get_object(Bucket=bucket_name, Key=filename).get('Body').read().decode('utf-8')
        except ClientError as e:
            if e.response['Error']['Code'] == 'NoSuchKey':
                existing_data = ""
            else:
                raise e
        combined_data = v_table_to_compare + "\n" + existing_data
        s3.put_object(Body=combined_data.encode('utf-8'), Bucket=bucket_name, Key=filename)
        # raise RuntimeError(f"Table comparison failed because {error_message}")


def compare_row_counts(conn, table_name, app_name, job_run_id, dwh_schema, lh_schema):
    logger.info(f"{app_name} : Step: Comparing Row Count ")
    dw_row_count_query = f'select count(1) from {dwh_schema}.{table_name}'
    lh_row_count_query = f'select count(1) from {table_name}'

    cur = conn.cursor()

    logger.info(f"{app_name} : executing query = {dw_row_count_query} ")
    cur.execute(dw_row_count_query)
    dw_ret = cur.fetchone()

    logger.info(f"{app_name} : executing query = {lh_row_count_query} ")
    cur.execute(lh_row_count_query)
    lh_ret = cur.fetchone()

    dw_row_count = dw_ret[0]
    lh_row_count = lh_ret[0]

    logger.info(f"{app_name} : dwh row count for {table_name} = {dw_row_count}")
    logger.info(f"{app_name} : lakehouse row count for {table_name} = {lh_row_count}")

    diff = lh_row_count - dw_row_count
    # create_date = str(datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))

    # create row in control table
    control_table_query = \
        f" insert into control_stats.dlc_migration_stats(job_run_id, table_name, step_name, dw_count, lh_count, variance, business_system)" \
        f" values ('{job_run_id}','{table_name}', 'row-count-check', {dw_row_count}, {lh_row_count}, {diff}, '{business_system_name}')"

    cur.execute(control_table_query)
    conn.commit()
    return diff


def compare_schema(conn, table_name, app_name, job_run_id, dwh_schema, lh_schema):
    logger.info(f"{app_name} : Step: Comparing Schema (Column names/count)")

    # not using following query as information_schema in dw_prod_db is not accessible. We may need it later
    # dw_query = f" select column_name, data_type from dw_prod_db.information_schema.columns where table_name = '{table_name}'"
    # lh_query = f" select column_name, data_type from information_schema.columns where table_name = '{table_name}'"

    dw_query = f" SELECT * FROM {dwh_schema}.{table_name} where 1=2"
    lh_query = f" SELECT * FROM {table_name} where 1=2"

    cur = conn.cursor()

    logger.info(f"{app_name} : executing query = {lh_query}")
    cur.execute(lh_query)
    # lh_ret = cur.fetchall()
    # lh_col_names = [x[0] for x in lh_ret]  # read the columns names
    lh_col_names = [f'"{desc[0]}"' for desc in cur.description]
    global lh_table_columns, dwh_table_columns
    lh_table_columns = []
    lh_table_columns.extend(lh_col_names)

    logger.info(f"{app_name} : executing query = {dw_query}")
    cur.execute(dw_query)
    dw_col_names = [f'"{desc[0]}"' for desc in cur.description]  # read the column names
    dwh_table_columns = []
    dwh_table_columns.extend(dw_col_names)

    # check the difference
    extra_cols_in_dw = set(dw_col_names) - set(lh_col_names)
    extra_cols_in_lh = set(lh_col_names) - set(dw_col_names)
    mismatched_cols_count = len(extra_cols_in_dw) + len(extra_cols_in_lh)

    # write to control table
    # create_date = str(datetime.datetime.now().strftime('%Y-%m-%d'))

    # create row in control table
    control_table_query = \
        f" insert into control_stats.dlc_migration_stats(job_run_id, table_name, step_name, dw_count, lh_count, variance, business_system)" \
        f" values ('{job_run_id}','{table_name}', 'schema-check', {len(dw_col_names)}, {len(lh_col_names)}, {mismatched_cols_count}, '{business_system_name}')"

    cur.execute(control_table_query)
    conn.commit()
    return mismatched_cols_count


def compare_data(conn, table_name, app_name, job_run_id, dwh_schema, lh_schema, columns_to_exclude):
    logger.info(f"{app_name} : Step: Comparing Data ")

    arr = table_name.split(".")
    print(arr)
    schema_name = arr[0]
    table_name_without_schema = arr[1]
    table_name_without_schema_no_quotes = table_name_without_schema.replace('"','')
    lh_schema_query = f"select column_name, data_type, is_nullable from information_schema.columns where (upper(table_name) = upper('{table_name_without_schema}') or upper(table_name) = upper('{table_name_without_schema_no_quotes}')) and upper(table_schema) = upper('{schema_name}')"
    print(lh_schema_query)

    cur = conn.cursor()
    cur.execute(lh_schema_query)
    schema_result = cur.fetchall()
    print(schema_result)

    col_info = {}
    for rec in schema_result:
        col_info[rec[0]] = {
            "col_name": rec[0],
            "col_type": rec[1]
        }
    if len(col_info) == 0:
        print(f"Could not find schema details for table {table_name}")
        raise ValueError(f"Could not find schema details for table {table_name}")

    lh_columns = [x for x in lh_table_columns if x not in columns_to_exclude]
    dwh_columns = [x for x in dwh_table_columns if x not in columns_to_exclude]

    new_lh_columns = []
    new_dwh_columns = []
    for col1 in lh_columns:
        col = col1.replace('"', '')
        alias = col1
        if 'character' in col_info[col]["col_type"]:
            new_lh_columns.append(f'rtrim(ltrim({col})) as {alias} ')
        else:
            new_lh_columns.append(col)

    for col1 in dwh_columns:
        col = col1.replace('"', '')
        alias = col1
        if 'character' in col_info[col]["col_type"]:
            new_dwh_columns.append(f'rtrim(ltrim({col})) as {alias} ')
        else:
            new_dwh_columns.append(col)

    lh_columns_str = ','.join(new_lh_columns)
    dwh_columns_str = ','.join(new_dwh_columns)

    data_check_query = f'''select count(*) from (
                (select {dwh_columns_str} from {dwh_schema}.{table_name} 
                except 
                select {lh_columns_str} from {table_name})
                union 
                (select {lh_columns_str} from {table_name} 
                except 
                select {dwh_columns_str} from {dwh_schema}.{table_name})
            )'''

    logger.info(f"{app_name} : executing query = {data_check_query}")
    cur.execute(data_check_query)
    ret = cur.fetchone()
    data_mismatched_row_count = ret[0]
    # write to control table
    # create_date = str(datetime.datetime.now().strftime('%Y-%m-%d'))
    control_table_query = \
        f" insert into control_stats.dlc_migration_stats(job_run_id, table_name, step_name, dw_count, lh_count, variance, business_system)" \
        f" values ('{job_run_id}','{table_name}', 'data-check',-1,-1, {data_mismatched_row_count}, '{business_system_name}')"

    cur.execute(control_table_query)
    conn.commit()
    return data_mismatched_row_count



