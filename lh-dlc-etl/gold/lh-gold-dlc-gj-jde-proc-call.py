import sys
import json
# from pyspark.sql.functions import input_file_name
from awsglue.utils import getResolvedOptions
import utility_modules
import boto3
from datetime import datetime
import logging
from boto3.dynamodb.conditions import Key, Attr
import psycopg2

logger = logging.getLogger()
logger.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
glue_client = boto3.client('glue')

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key', 'WORKFLOW_NAME', 'WORKFLOW_RUN_ID', 'SSM_PARAMETER_NAME'])

v_env = args['ENV'].lower().strip()
logger.info(f"v_env={v_env}")
v_env = args['ENV'].lower().strip()
v_config_key = args['config_key']
logger.info(f"env = {v_env}, config_key = {v_config_key}")
AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)
v_error=''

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
        raise Exception("Unexpected error in get_running_job_id: {}".format(e))


def scan_process_log(filter_expression):
    try:
        dynamodb = boto3.resource('dynamodb')
        process_log_table_name = utility_modules.v_process_log_table_name.replace('<env>', v_env)
        dynamodb_table = dynamodb.Table(process_log_table_name)
        response = dynamodb_table.scan(
            FilterExpression=filter_expression,
        )
        response_code = response['ResponseMetadata']['HTTPStatusCode']
        data = response['Items']
        print("From INITIAL Phase of Pagination, Number of records:", len(data))

        while 'LastEvaluatedKey' in response:
            response = dynamodb_table.scan(
                ExclusiveStartKey=response['LastEvaluatedKey'],
                FilterExpression=filter_expression,
            )
            response_code = response['ResponseMetadata']['HTTPStatusCode']
            print("response_code:", response_code)
            if response_code != 200:
                raise RuntimeError(
                    "scan_process_log: ERROR in data scan in PAGINATION Section, as response_code is not Equal to 200 ")

            print("Current Phase of Pagination, Number of records:", len(response['Items']))
            data.extend(response['Items'])

        records = data  # response['Items']
        print("records:", records)
        print("After FULL Phase of Pagination, Number of records:", len(records))
        return response_code, records
    except Exception as e:
        print("scan_process_log: ERROR Captured during boto3 call:{}".format(e))
        raise e


job_run_id = get_running_job_id(args['JOB_NAME'])

workflow_name = args['WORKFLOW_NAME']
workflow_run_id = args['WORKFLOW_RUN_ID']

print("workflow_name is --->:", workflow_name)
print("workflow_run_id is --->:", workflow_run_id)
workflow_params = glue_client.get_workflow_run_properties(Name=workflow_name, RunId=workflow_run_id)["RunProperties"]
print("workflow_params is --->:", workflow_params)

config_name=workflow_params['config_name']
print("config_name is --->:", config_name)

response = utility_modules.scan_dynamo_config_by_key(v_config_key)   #v_config_key=jde_proc_data_load

config_records = response['Items']

if len(config_records) != 1:
    raise ValueError(
        "scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(
            config_records))

proc_start_time = str(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
config_record = config_records[0]
app_name = config_record['app_name']   #JDE_TO_REDSHIFT

redshift_secret_name = config_record["redshift_secret_name"].format(ENV=ENV)
logger.info("{app_name}: Starting SSM Fetch".format(app_name=app_name))
redshift_host, redshift_dbname, redshift_port = utility_modules.ssm_parameter_name(args['SSM_PARAMETER_NAME'])
logger.info("{app_name}: Ending SSM Fetch".format(app_name=app_name))
redshift_username, redshift_password = utility_modules.get_secret(redshift_secret_name)
logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))

url_connect = f"jdbc:redshift://{redshift_host}:{redshift_port}/{redshift_dbname}"

# as we are reading directly from output of bronze, is_process_ingested won't be available.
fe = (Key('ID-Key').begins_with(app_name)                            #JDE_TO_REDSHIFT   search in log with this prefix
      & Attr('{}'.format('is_raw_ingested')).eq('Yes')                                   #Bronze completed
      & Attr('{}'.format('is_redshift_ingested')).eq('Yes')                                 #Redshift completed
      & (Attr('{}'.format('is_proc_completed')).eq('') | Attr('is_proc_completed').not_exists())
      & Attr('{}'.format("jde_spark_job_config_mappings_key")).eq(config_name))         #Config name e.g. config_15


response_code, records = scan_process_log(fe)                #Get latest log with this config

print("records--------->", records)

try:
    latest_record = records[0]  # by default 1st record
except Exception as e:
    v_error = str(e)
    raise RuntimeError("{app_name}: has failed with error while trying for latest log entry: {v_error}".format(app_name=app_name, v_error=v_error))

if len(records) > 1:
    latest_record = max(records, key=lambda x: x['src_create_date'])

print(f" latest_record {latest_record}")              #latest log for the config

#Initialize a S3 client
s3client = boto3.client('s3')

#Get Config
jde_redshift_config_response = utility_modules.scan_dynamo_config_by_key('Jde_redshift_config')
jde_redshift_config = jde_redshift_config_response['Items']
if len(jde_redshift_config) != 1:
    raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))

config = json.loads(jde_redshift_config[0][config_name])
print("config is --->", config)

try:
    proc_mappings = config["proc_mappings"]                              #Get table mappings from config
except Exception as e:
    v_error = str(e)
    logger.info("{app_name}: There are no procedures to be executed for this config. Exiting the code successfully".format(app_name=app_name))
    sys.exit(0)
print("config is of type ---> ",type(config))

#Get the last run proc key
v_last_run_proc_key=latest_record.get("last_run_proc_key", '')
#v_last_run_proc_key="PRODDTA.F4013"
print("v_last_run_proc_key is --->", v_last_run_proc_key)

#Get all the config keys
keys = list(proc_mappings.keys())

#Determine start key based on last run proc
start_index = keys.index(v_last_run_proc_key) if v_last_run_proc_key in keys else 0

try:
    print("host=",redshift_host)
    print("port=",redshift_port)
    print("dbname=",redshift_dbname)
    print("username=",redshift_username)
    conn = psycopg2.connect(
        host=redshift_host,
        port=redshift_port,
        database=redshift_dbname,
        user=redshift_username,
        password=redshift_password
        )        
    cur = conn.cursor()

    for key in keys[start_index:]:
        jde_table=key
        proc_name=proc_mappings[key]
        v_last_run_proc_key=key
        logger.info("{app_name}: CALLING PROCEDURE {proc_name} for jde_table:{jde_table}".format(app_name=app_name,proc_name=proc_name,jde_table=jde_table))
        cur.execute("CALL {};".format(proc_name))
        logger.info("{app_name}: Execution of PROCEDURE {proc_name} is Completed for jde_table:{jde_table}".format(app_name=app_name,proc_name=proc_name,jde_table=jde_table))
        conn.commit()
        logger.info("{app_name}: Connection Commit is done in PG".format(app_name=app_name))

    #Close the cursor and connection after execution of Loop
    cur.close()
    conn.close()
    

except Exception as e:
    v_error = str(e)

    #Close the cursor and connection for any exception
    cur.close()
    conn.close()

    if len(v_error) > 500:
        try:
            logger.error(
                "{app_name}: Since ERROR string is more than 500 characters,Trying to parse the error, error:{e}".format(
                    app_name=app_name, e=e))
            v_error_short = v_error.split("Caused by:")[1].split("at ")[0]
        except Exception as e1:
            logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name, e=e1))
            try:
                v_error_short = v_error.split("Trace:")[1].split("Exception:")[1]
            except Exception as e2:
                logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name, e=e2))
                v_error_short = v_error[:500]
    else:
        v_error_short = v_error

if v_error != '':
    is_proc_completed=''
else:
    is_proc_completed='Yes'

process_log_record = {
    "ID-Key": latest_record['ID-Key'],
    "raw_ingest_start_time": latest_record['raw_ingest_start_time'],
    "glue_proc_job_run_id": job_run_id,
    "raw_ingest_errors": v_error,
    "proc_start_time": proc_start_time,
    "is_proc_completed": is_proc_completed,
    "last_run_proc_key":v_last_run_proc_key
}
print(f"process_log_record: {process_log_record}")

response_code, attribute_changed_value = utility_modules.process_log_updation(process_log_record, 'redshift_proc_end')

notification_update_items = {
    'id_key': v_config_key,
    'glue_redshift_job_id': args['JOB_NAME'],
    'glue_redshift_job_run_id': job_run_id,
    'app_name': app_name,
    'src_file_name': 'NA',
    'wf_name': workflow_name,
    'redshift_schema': 'NA',
    'input_data_path': 'NA',
    'target_table_name': 'NA',
    'procedure_to_call': '',
    'config_name': config_name
}
print(f"notification_update_items: {notification_update_items}")
v_layer_type = "REDSHIFT_PROC_CALL"
if v_error != '':
    utility_modules.message_content(notification_update_items, v_error, v_layer_type, v_env)
    raise RuntimeError("{app_name}: has failed with errors: {v_error}".format(app_name=app_name, v_error=v_error))
