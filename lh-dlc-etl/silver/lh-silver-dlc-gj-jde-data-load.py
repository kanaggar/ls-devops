import sys
import json
from pyspark.sql.functions import input_file_name
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
import utility_modules
import boto3
from datetime import datetime
import logging
from boto3.dynamodb.conditions import Key, Attr

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
glue_client = boto3.client('glue')
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME','config_key','WORKFLOW_NAME','WORKFLOW_RUN_ID'])

sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)
job.init(args['JOB_NAME'], args)

workflow_name = args['WORKFLOW_NAME']
workflow_run_id = args['WORKFLOW_RUN_ID']
workflow_params = glue_client.get_workflow_run_properties(Name=workflow_name,
                                        RunId=workflow_run_id)["RunProperties"]
config_name = workflow_params['config_name']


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
        # print("records:", records)
        print("After FULL Phase of Pagination, Number of records:", len(records))
        return response_code, records
    except Exception as e:
        print("scan_process_log: ERROR Captured during boto3 call:{}".format(e))
        raise e


v_env = args['ENV'].lower().strip()
print("v_env=", v_env)
v_config_key = args['config_key']
print("v_config_key is ", v_config_key)

start_timestamp = datetime.today().strftime("%Y-%m-%d-%H:%M:%S")
v_year, v_month, v_day = datetime.today().strftime("%Y"), datetime.today().strftime("%m"), datetime.today().strftime("%d")

current_ts = datetime.now()
current_ts_formatted2 = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
v_process_start_time = current_ts_formatted2
current_ts_formatted = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
logger.info(f"current_ts_formatted= {current_ts_formatted}")

job_run_id = get_running_job_id(args['JOB_NAME'])
v_env = args['ENV'].lower().strip()
v_config_key = args['config_key']
logger.info("env = {v_env}, config_key = {v_config_key}".format(v_env=v_env, v_config_key=v_config_key))

AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)

logger.info(f"Scanning dynamodb config table for config_key : {v_config_key} ")
response_silver = utility_modules.scan_dynamo_config_by_key(v_config_key)

config_records = response_silver['Items']

if len(config_records) != 1:
    raise ValueError(
        "scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(
            config_records))

config_record = config_records[0]
app_name = config_record['app_name']

jde_redshift_config_response = utility_modules.scan_dynamo_config_by_key('Jde_redshift_config')
jde_redshift_config = jde_redshift_config_response['Items']
if len(jde_redshift_config) != 1:
    raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))

config_data = json.loads(jde_redshift_config[0][config_name])
print("config is --->", config_data)

table_mappings = config_data["temp_table_mappings"]

fe = (Key('ID-Key').begins_with(app_name)
      & Attr('{}'.format('is_raw_ingested')).eq('Yes')
      & Attr('{}'.format('is_process_ingested')).eq('')
      & Attr('{}'.format('is_redshift_ingested')).eq('')
      & Attr('{}'.format("jde_spark_job_config_mappings_key")).eq(config_name))

response_code, records = scan_process_log(fe)

print("records--------->",records)

latest_record = records[0]  # by default 1st record

if len(records) > 1:
    latest_record = max(records, key=lambda x: x['src_create_date'])

bronze_output_csv_file_location = latest_record['output_csv_file_location']
output_bucket = config_record["jde_output_bucket"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
output_prefix = config_record["jde_output_prefix"]
paths = set()

job_id = args['JOB_NAME']


notification_update_items = {
    'id_key': v_config_key,
    'glue_process_job_id': job_id,
    'glue_process_job_run_id': '',
    'app_name': app_name,
    'process_folder_name': 'NA',
    'process_file_name': 'NA',
    'src_file_name': 'NA',
    'wf_name': workflow_name,
    'config_name': config_name
}


for jde_table, redshift_table in table_mappings.items():
    path = bronze_output_csv_file_location + "/" + redshift_table + "_csv"
    print("path", path)
    paths.add(path)

unique_input_paths = set(paths)
logger.info(f"paths to read : {unique_input_paths}")
silver_job_output_path = 's3://' + output_bucket + '/' + output_prefix+"/"+v_year+"/"+v_month+"/"+v_day+"/"


def process_files(path):
    output_path = silver_job_output_path + path.split("/")[-1] + '/'
    print(f"output path : {output_path}")
    input_file_path =path + '/' + '*'
    df = spark.read.csv(input_file_path,inferSchema=False, header=True, nullValue='NULL_VALUE')
    df.write.format("csv").option("nullValue", "NULL_VALUE").option("delimiter", ",").option("header", True).option("ignoreLeadingWhiteSpace", False).option("ignoreTrailingWhiteSpace", False).mode("overwrite").save(output_path)
    df.show(5)


v_error = ''
# process files from each folder in the input path
try:
    for path in unique_input_paths:
        process_files(str(path))
except Exception as e:
    v_error = str(e)

if len(v_error) > 500:
    try:
        logger.error(
            "{app_name}: Since ERROR string is more than 500 characters,Trying to parse the error, error:{e}".format(
                app_name=app_name, e=e ))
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

v_key_val = latest_record["ID-Key"]
v_raw_ingest_start_time = latest_record["raw_ingest_start_time"]
update_info_dict = {
    'ID-Key': v_key_val,
    'raw_ingest_start_time': v_raw_ingest_start_time,
    'raw_folder_name': latest_record['raw_folder_name'],
    'glue_process_job_id': job_id,
    'glue_process_job_run_id': job_run_id,
    'process_folder_name': silver_job_output_path,
    'process_error': v_error_short,
    'process_file_name': '',
    'process_data_count': '',
    'process_start_time': v_process_start_time
}
response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, 'process_end')

notification_update_items['process_folder_name'] = output_bucket

v_layer_type = "PROCESS"
if v_error != '':
    utility_modules.message_content(notification_update_items, v_error, v_layer_type, v_env)
    raise RuntimeError("{app_name}: has failed with errors: {v_error}".format(app_name=app_name, v_error=v_error))

job.commit()
