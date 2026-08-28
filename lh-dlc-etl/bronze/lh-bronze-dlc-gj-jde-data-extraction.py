import sys
import json
import logging
from datetime import datetime
import time
import pyspark.sql.functions as F
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from pyspark.conf import SparkConf
from awsglue.context import GlueContext
from awsglue.job import Job
import utility_modules
import boto3

glue_client = boto3.client('glue')

logger = logging.getLogger()
logger.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key', 'WORKFLOW_NAME', 'WORKFLOW_RUN_ID'])
v_job_name = args['JOB_NAME']
workflow_name = args['WORKFLOW_NAME']
workflow_run_id = args['WORKFLOW_RUN_ID']

workflow_params = glue_client.get_workflow_run_properties(Name=workflow_name,
                                                          RunId=workflow_run_id)["RunProperties"]
print("workflow_params---> ", workflow_params)
config_name = workflow_params['config_name']

conf = SparkConf().set("spark.jars", "/tmp/ojdbc8.jar,/tmp/oraclepki-21.7.0.0.jar,/tmp/osdt_core-21.7.0.0.jar,/tmp/osdt_cert-21.7.0.0.jar")
sc = SparkContext(conf=conf)
glueContext = GlueContext(sc)
spark = glueContext.spark_session
spark.conf.set("spark.decimalOperations.allowPrecisionLoss", True)
# spark.conf.set("spark.sql.decimalOperations.allowPrecisionLoss", False)


job = Job(glueContext)
job.init(v_job_name, args)
secrets_manager_client = boto3.client('secretsmanager')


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


job_run_id = get_running_job_id(v_job_name)

start_timestamp = datetime.today().strftime("%Y-%m-%d-%H:%M:%S")
v_year, v_month, v_day = datetime.today().strftime("%Y"), datetime.today().strftime("%m"), \
    datetime.today().strftime("%d")

current_ts = datetime.now()
current_ts_formatted2 = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
v_process_start_time = current_ts_formatted2
current_ts_formatted = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
logger.info(f"current_ts_formatted= {current_ts_formatted}")
v_env = args['ENV'].lower().strip()
v_config_key = args['config_key']

logger.info("env = {v_env}, config_key = {v_config_key}".format(v_env=v_env, v_config_key=v_config_key))

v_error = ''
v_error_short = ''
v_is_raw_ingested = 'No'
v_raw_folder_name = ''
v_file_size = 0
v_layer_type = "RAW"
v_end_zone = 'na'
v_id_key = 'NA'
insert_flag = False

notification_update_items = {'id_key': 'NA',
                             'glue_ingest_job_id': 'NA',
                             'glue_ingest_job_run_id': 'NA',
                             'app_name': 'NA', 'wf_name': 'NA',
                             'src_file_name': 'NA'
                             }

AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)

response = utility_modules.scan_dynamo_config_by_key(v_config_key)
config_records = response['Items']
if len(config_records) != 1:
    raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))

config_record = config_records[0]
app_name = config_record['app_name']

secret_name = config_record["secret_name"].format(ENV=ENV)
region_name = config_record["region_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)

jdbc_url, username, password = utility_modules.get_jde_connection_params_from_secret_manager(secret_name)

raw_s3_bucket_name = config_record['raw_s3_bucket_name'].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
raw_s3_folder_name = config_record['raw_s3_folder_name']
wf_name = config_record['wf_name'].format(ENV=ENV)

ingestion_subject = config_record['ingestion_subject']
source = config_record['source']

jde_redshift_config_response = utility_modules.scan_dynamo_config_by_key('Jde_redshift_config')
jde_redshift_config = jde_redshift_config_response['Items']
if len(jde_redshift_config) != 1:
    raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,jde_redshift_config={}".format(jde_redshift_config))

spark_job_config = json.loads(jde_redshift_config[0][config_name])
print("config is --->", spark_job_config)

table_mappings = spark_job_config["temp_table_mappings"]
print("table_mappings is --->", table_mappings, type(table_mappings))

where_expressions = spark_job_config.get("where_expressions", {})
table_queries = spark_job_config.get("table_queries", {})

s3_output_created_time = str(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
output_csv_file_location = "s3://" + raw_s3_bucket_name + "/" + raw_s3_folder_name + "/" + v_year + "/" + v_month + "/" + v_day + "/"


def read_from_jde_parallel(jde_table, redshift_table, columns, table_queries, where_expressions):
    where_expression = where_expressions.get(jde_table)
    table_query = table_queries.get(jde_table)
    if where_expression:
        query = f"SELECT {columns} from {jde_table} where {where_expression}"
        print("query is --->", query)
        # explain_result = spark.sql(query).explain()
        # print("explain_result-->",explain_result)
    elif table_query:
        query = f"{table_query}"
        print("query is --->", query)
    else:
        query = f"SELECT {columns} from {jde_table}"
        print("query is --->", query)
    logger.info(f"{app_name} : Executing query = {query}")
    print("output locations are:", output_csv_file_location)

    partitions = spark.read.option("inferSchema", False) \
        .format("jdbc") \
        .option("url", jdbc_url) \
        .option("user", username) \
        .option("password", password) \
        .option("oracle.net.tns_admin","/tmp") \
        .option("oracle.net.wallet_location", "(SOURCE=(METHOD=file)(METHOD_DATA=(DIRECTORY=/tmp)))") \
        .option("javax.net.ssl.keyStore","/tmp/cwallet.sso") \
        .option("javax.net.ssl.keyStoreType", "sso") \
        .option("query", query) \
        .load().repartition(8)

    partitions.write.option("nullValue", "NULL_VALUE").option("ignoreLeadingWhiteSpace", False).option("ignoreTrailingWhiteSpace", False).mode("overwrite").csv(output_csv_file_location + f"{redshift_table}_csv/", header=True, sep=",")
    return partitions


try:
    for jde_table, redshift_table in table_mappings.items():
        columns = spark_job_config["column_mappings"].get(jde_table)
        print("columns", columns)
        # calling read data from jde in parallel
        partitions = read_from_jde_parallel(jde_table, redshift_table, columns, table_queries, where_expressions)
        partitions.show(5)
        partitions.printSchema()
        v_is_raw_ingested = 'Yes'
except Exception as e:
    v_error = str(e)
if len(v_error) > 500:
    try:
        logger.error("{app_name}: Since ERROR string is more than 500 characters,Trying to parse the error, error:{e}".format(app_name=app_name, e=e))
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


current_time_in_millis = round(time.time() * 1000)
execution_log_item_id = f'{app_name}_{current_time_in_millis}'
log_dynamodb_items = {
    'id_key': execution_log_item_id, 'raw_ingest_start_time': start_timestamp,
    'glue_ingest_job_id': v_job_name, 'glue_ingest_job_run_id': job_run_id,
    'ingestion_subject': ingestion_subject, 'raw_file_name': '',
    'bucket_name': raw_s3_bucket_name, 'target_s3_path': raw_s3_folder_name,
    'src_create_date': s3_output_created_time, 'src_file_name': '', 'data_source': source,
    'src_file_path': '', 'file_size': '', 'output_csv_file_location': output_csv_file_location,
    'jde_spark_job_config_mappings_key': config_name
}
logger.info("{app_name}: Items prepared to insert into log table:{log_dynamodb_items}".format(app_name=app_name, log_dynamodb_items=log_dynamodb_items))
exec_log_dynamodb_items = utility_modules.prepare_log_info_items(log_dynamodb_items, v_error_short, v_is_raw_ingested)

log_error_code = utility_modules.process_log_insertion(exec_log_dynamodb_items)

if v_error != '':
    notification_update_items = {'id_key': v_config_key,
                                 'glue_ingest_job_id': v_job_name,
                                 'glue_ingest_job_run_id': job_run_id,
                                 'app_name': app_name, 'wf_name': wf_name,
                                 'src_file_name': '', 'config_name': config_name
                                 }
    utility_modules.message_content(notification_update_items, v_error, v_layer_type, v_env)
    raise RuntimeError("{app_name}: has failed with errors: {v_error}".format(app_name=app_name, v_error=v_error))
job.commit()
