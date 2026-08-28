import sys
import json
# from pyspark.sql.functions import input_file_name
import pyspark.sql.functions as F
from pyspark.sql.functions import to_date
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.dynamicframe import DynamicFrame, DynamicFrameReader, DynamicFrameWriter, DynamicFrameCollection
from awsglue.job import Job
import utility_modules
import boto3
from datetime import datetime
import logging
from boto3.dynamodb.conditions import Key, Attr

logger = logging.getLogger()
logger.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
glue_client = boto3.client('glue')

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'TempDir', 'config_key', 'query_file_name', 'target_table_name','SSM_PARAMETER_NAME', 'app_name'])
v_query_file_name = args['query_file_name']
v_target_table_name = args['target_table_name']

job_id = args['JOB_ID']

sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)
job.init(args['JOB_NAME'], args)

v_env = args['ENV'].lower().strip()
logger.info(f"v_env={v_env}")
v_env = args['ENV'].lower().strip()
v_config_key = args['config_key']
logger.info(f"env = {v_env}, config_key = {v_config_key}")
AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)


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


job_run_id = get_running_job_id(args['JOB_NAME'])

response_gold = utility_modules.scan_dynamo_config_by_key(v_config_key)

config_records = response_gold['Items']

if len(config_records) != 1:
    raise ValueError(
        "scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(
            config_records))

redshift_start_time = str(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
config_record = config_records[0]
app_name = args['app_name']

redshift_secret_name = config_record["redshift_secret_name"].format(ENV=ENV)
logger.info("{app_name}: Starting SSM Fetch".format(app_name=app_name))
redshift_host, redshift_dbname, redshift_port = utility_modules.ssm_parameter_name(args['SSM_PARAMETER_NAME'])
logger.info("{app_name}: Ending SSM Fetch".format(app_name=app_name))
redshift_username, redshift_password = utility_modules.get_secret(redshift_secret_name)
logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))

redshift_connection_name = config_record["redshift_connection_name"].format(ENV=ENV)

url_connect = f"jdbc:redshift://{redshift_host}:{redshift_port}/{redshift_dbname}"

fe = (Key('ID-Key').begins_with(app_name)
      & Attr('{}'.format('is_raw_ingested')).eq('Yes')
      & Attr('{}'.format('is_process_ingested')).eq('Yes')
      & Attr('{}'.format('is_redshift_ingested')).eq(''))

response_code, records = scan_process_log(fe)

latest_record = records[0]  # by default 1st record

if len(records) > 1:
    latest_record = max(records, key=lambda x: x['src_create_date'])

print(f" latest_record {latest_record}")


def getting_schema(table_name):
    sql_query = f"select * from {table_name} limit 1"
    print(f"Fetching schema for the table {table_name}")
    schema_df = spark.read.format("jdbc") \
        .option("inferSchema", "true") \
        .option("url", url_connect) \
        .option("user", redshift_username) \
        .option("password", redshift_password) \
        .option("query", sql_query) \
        .load()
    schema_df.show(truncate=False)
    print(f"Printing schema for {table_name} the database:")
    schema_df.printSchema()
    schema_for_table = schema_df.schema
    return schema_for_table


def getting_schema_as_json(table_name):
    schema_name = 'rdb'
    table_name_without_schema = table_name
    if "." in table_name:
        arr = table_name.split(".")
        schema_name = arr[0]
        table_name_without_schema = arr[1]

    lh_schema_query = f" select column_name, data_type, is_nullable from information_schema.columns where upper(table_name) = upper('{table_name_without_schema}') and table_schema='{schema_name}'"

    print(f"Fetching schema for the table {table_name} using information_schema table")
    schema_df = spark.read.format("jdbc") \
        .option("inferSchema", "true") \
        .option("url", url_connect) \
        .option("user", redshift_username) \
        .option("password", redshift_password) \
        .option("query", lh_schema_query) \
        .load()
    schema_df.show(truncate=False)
    print(f"Printing schema for {table_name} the database:")
    all_data = schema_df.collect()
    # print(type(all_data))
    columns_info = None
    if len(all_data) > 0:
        columns_info = {}
        for row in all_data:
            columns_info[row[0]] = {'col_type': row[1], 'col_nullable': row[2]}
    return columns_info


def process_files(path, custom_schema, columns_info):
    input_file_path = path + '/' + '*'
    print(" input path is ------>", path)
    df = spark.read.option("multiline", "true").option("quote", '"').option("escape", "\\") \
            .option("escape", '"').csv(input_file_path, header=True, schema=custom_schema, nullValue='NULL_VALUE')


    if columns_info is None:
        for t in df.dtypes:
            if 'string' in t[1]:
                df = df.withColumn(t[0], F.coalesce(t[0], F.lit('')))
            elif 'date' in t[1]:
                df = df.withColumn(t[0], F.coalesce(t[0], to_date(F.lit('1900-01-01'), 'yyyy-MM-dd')))
            elif 'boolean' in t[1]:
                df = df.withColumn(t[0], F.coalesce(t[0], F.lit(False)))
            elif 'decimal' in t[1]:
                df = df.withColumn(t[0], F.coalesce(t[0], F.lit(0)))
            elif 'timestamp' in t[1]:
                default_time = datetime(1980, 1, 1, 0, 0, 0, 0)
                df = df.withColumn(t[0], F.coalesce(t[0], F.lit(default_time)))
    else:
        for t in df.dtypes:
            df = df.withColumn(t[0], F.when(F.trim(F.col(t[0])) == 'NULL_VALUE', F.lit(None)).otherwise(F.col(t[0])))
            if columns_info[t[0]]['col_nullable'] == 'NO':
                if 'string' in t[1]:
                    df = df.withColumn(t[0], F.coalesce(t[0], F.lit('')))
                elif 'date' in t[1]:
                    df = df.withColumn(t[0], F.coalesce(t[0], to_date(F.lit('1900-01-01'), 'yyyy-MM-dd')))
                elif 'boolean' in t[1]:
                    df = df.withColumn(t[0], F.coalesce(t[0], F.lit(False)))
                elif 'decimal' in t[1]:
                    df = df.withColumn(t[0], F.coalesce(t[0], F.lit(0)))
                elif 'timestamp' in t[1]:
                    default_time = datetime(1900, 1, 1, 0, 0, 0, 0)
                    df = df.withColumn(t[0], F.coalesce(t[0], F.lit(default_time)))

    df.show(10)
    print(f"count for file {path} is :", df.count())
    df.printSchema()
    dynamic_df = DynamicFrame.fromDF(df, glueContext, "dynamic_df")
    return dynamic_df


process_folder_name = latest_record['process_folder_name']
print(f"process_folder_name {process_folder_name}")

v_error = ''
v_error_short = ''
connection_options = {
    "url": url_connect,
    "user": redshift_username,
    "password": redshift_password,
    "preactions": "",
    "dbtable": "",
    "database": redshift_dbname
}
try:

    custom_schema = getting_schema(v_target_table_name)
    columns_info = getting_schema_as_json(v_target_table_name)
    preactions = f"""truncate {v_target_table_name}"""
    print("preactions --->", preactions)
    print(f"Table to be populated is {v_target_table_name}, source: {v_query_file_name}")

    path = process_folder_name + v_query_file_name + '_csv'
    connection_options['dbtable'] = v_target_table_name
    connection_options['preactions'] = preactions

    dynamic_df = process_files(path, custom_schema, columns_info)

    resolvechoice0 = ResolveChoice.apply(frame=dynamic_df, choice="make_cols", transformation_ctx="resolvechoice0")
    datasink0 = glueContext.write_dynamic_frame.from_jdbc_conf(
        frame=resolvechoice0,
        catalog_connection=redshift_connection_name,
        connection_options=connection_options,
        redshift_tmp_dir=args['TempDir'],
        transformation_ctx="datasink0"
    )
    print(f"Data written successfully to table {v_target_table_name}")

except Exception as e:
    v_error = str(e)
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

process_log_record = {
    "ID-Key": latest_record['ID-Key'],
    "raw_ingest_start_time": latest_record['raw_ingest_start_time'],
    "glue_redshift_job_id": job_id,
    "glue_redshift_job_run_id": job_run_id,
    "redshift_error": v_error_short,
    "redshift_start_time": redshift_start_time,
    "is_redshift_ingested": "Yes",
}
print(f"process_log_record: {process_log_record}")

response_code, attribute_changed_value = utility_modules.process_log_updation(process_log_record, 'redshift_end')

notification_update_items = {
    'id_key': v_config_key,
    'glue_redshift_job_id': job_id,
    'glue_redshift_job_run_id': job_run_id,
    'app_name': app_name,
    'src_file_name': 'NA',
    'wf_name': 'NA',
    'redshift_schema': 'NA',
    'input_data_path': 'NA',
    'target_table_name': 'NA'
}

v_layer_type = "REDSHIFT_COPY_CALL"
if v_error != '':
    utility_modules.message_content(notification_update_items, v_error, v_layer_type, v_env)
    raise RuntimeError("{app_name}: has failed with errors: {v_error}".format(app_name=app_name, v_error=v_error))

job.commit()
