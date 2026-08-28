import sys
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.sql import SparkSession
from pyspark.sql.types import StructType, StructField, StringType
from pyspark.sql.functions import expr
import boto3
import utility_modules
from datetime import datetime, timedelta

### @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME', 'app_name', 'secret_name', 'secret_region_name', 'source_table_name', 'target_table_name','number_of_days_to_scan'])

##lh-nonprod-gold-gtn-gj-dynamodb-2-rds-plog-fetch
#v_glue_job_id='lfs-gj-dynamodb-2-rds-plog-fetch'
v_glue_job_id='NA'

###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
v_key_val,app_name,v_env="NA","NA","NA"
v_error = ""
v_layer_type="DYNAMO_TABLES_DATA_LOAD_TO_RDS"
error_update_items = {'id_key': v_key_val, 'glue_job_id': v_glue_job_id, 'glue_wf_name': 'lfs-gwf-gtn-latest-data-source-refresh'}

spark = SparkSession.builder.appName(app_name).getOrCreate()
glueContext = GlueContext(spark)
logger = glueContext.get_logger()

############################################################################################################################################
    
try:

    v_env=args['ENV'].lower().strip()
    print("v_env=",v_env)

    v_glue_job_id='lh-{v_env}-gold-gtn-gj-dynamodb-2-rds-plog-fetch'.format(v_env=v_env)
    v_job_run_id = utility_modules.get_glue_job_run_id(v_glue_job_id)    
    error_update_items['glue_job_run_id'] = v_job_run_id
    
    AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV,APP = utility_modules.get_aws_paramteres(v_env)
    
    app_name = args['app_name']
    
    error_update_items['app_name'] = app_name
    
    spark = SparkSession.builder.appName(app_name).getOrCreate()
    glueContext = GlueContext(spark)
    logger = glueContext.get_logger()
    job = Job(glueContext)
    job.init(args['JOB_NAME'], args)
    
    #####################################################################################################################################
    ### By default we would scan last 30 days of data ,if there is no scan days parameter is passed from outside
    try:
        number_of_days_to_scan = args['number_of_days_to_scan']
    except:
        number_of_days_to_scan=30

    logger.info("{app_name}: number_of_days_to_scan={number_of_days_to_scan}".format(app_name=app_name,number_of_days_to_scan=number_of_days_to_scan))
    
    # Calculate the timestamp for number_of_days_to_scan days ago
    days_ago = datetime.now() - timedelta(days=int(number_of_days_to_scan))
    #days_ago_timestamp = int(days_ago.timestamp())
    days_ago_timestamp_str = days_ago.strftime("%Y-%m-%d %H:%M:%S")
    
    # Define the Expressions for data filtration for dynamo fetch
    expression_attribute_values = {":x_days_ago": days_ago_timestamp_str}
    expression_attribute_names = {"#sortKey": "raw_ingest_start_time"}
    fetch_expr = " ".join(["attribute_exists(#sortKey) AND #sortKey >= :x_days_ago"])
    
    #####################################################################################################################################
    
    secret_name = args['secret_name'].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
    region_name = args['secret_region_name'].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
    
    v_spark_write_mode = "overwrite"
    v_target_table_name = args['target_table_name']
    
    error_update_items['target_table_name'] = v_target_table_name
    
    #####################################################################################################################################
    dynamodb = boto3.resource('dynamodb')
    table_name = args['source_table_name']
    #####################################################################################################################################
    
    ######################################################################################################
    
    logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))
    username, password, url, driver_class = utility_modules.get_secret(secret_name, region_name)
    logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))
    
    ######################################################################################################
    
    # Define the JSON schema
    json_schema = StructType([
        StructField("ID-Key", StringType(), True),
        StructField("raw_ingest_start_time", StringType(), True),
        StructField("raw_ingest_end_time", StringType(), True),
        StructField("ingestion_subject", StringType(), True),
        StructField("ingest_end_time", StringType(), True),
        StructField("is_raw_ingested", StringType(), True),
        StructField("data_source", StringType(), True),
        StructField("src_file_name", StringType(), True),
        StructField("src_file_path", StringType(), True),
        StructField("src_Filesize", StringType(), True),
        StructField("src_create_date", StringType(), True),
        StructField("glue_ingest_job_id", StringType(), True),
        StructField("glue_ingest_job_run_id", StringType(), True),
        StructField("raw_folder_Name", StringType(), True),
        StructField("raw_file_name", StringType(), True),
        StructField("raw_data_count", StringType(), True),
        StructField("raw_ingest_errors", StringType(), True),
        StructField("process_start_time", StringType(), True),
        StructField("process_end_time", StringType(), True),
        StructField("is_process_ingested", StringType(), True),
        StructField("glue_process_job_id", StringType(), True),
        StructField("glue_process_job_run_id", StringType(), True),
        StructField("process_folder_name", StringType(), True),
        StructField("process_file_name", StringType(), True),
        StructField("process_error", StringType(), True),
        StructField("process_zone_qualitycheck", StringType(), True),
        StructField("process_data_count", StringType(), True),
        StructField("rds_start_time", StringType(), True),
        StructField("rds_end_time", StringType(), True),
        StructField("is_rds_ingested", StringType(), True),
        StructField("glue_rds_job_id", StringType(), True),
        StructField("glue_rds_job_run_id", StringType(), True),
        StructField("rds_data_count", StringType(), True),
        StructField("rds_error", StringType(), True)
    ])
    
    
    def scan_full_process_log():
        try:
            dynamodb_table = dynamodb.Table(table_name)
        except Exception as e:
            logger.error(
                "{app_name}: scan_process_log: ERROR captured during boto3 call:{e}".format(app_name=app_name, e=e))
            raise e
    
        try:
            response = dynamodb_table.scan(FilterExpression=fetch_expr,
                                           ExpressionAttributeValues=expression_attribute_values,
                                           ExpressionAttributeNames=expression_attribute_names)
        except Exception as e:
            logger.error(
                "{app_name}: scan_process_log: ERROR captured during boto3 call:{e}".format(app_name=app_name, e=e))
            raise e
            

        response_code = response['ResponseMetadata']['HTTPStatusCode']
        logger.info("{app_name}:From INITIAL Phase of Pagination response_code:{response_code}".format(app_name=app_name,response_code=response_code))
        if response_code != 200:
            raise RuntimeError("scan_process_log: ERROR in data scan initial section, as response_code is not Equal to 200 ")
        
        data = response['Items']
        logger.info("{app_name}:From INITIAL Phase of Pagination ,Number of records:{recs}".format(app_name=app_name,recs=len(data)))
        
        while 'LastEvaluatedKey' in response:
            response = dynamodb_table.scan(ExclusiveStartKey=response['LastEvaluatedKey'],
                                           FilterExpression=fetch_expr,
                                           ExpressionAttributeValues=expression_attribute_values,
                                           ExpressionAttributeNames=expression_attribute_names)
        
            response_code = response['ResponseMetadata']['HTTPStatusCode']
            logger.info("{app_name}:From Loop Phase of Pagination response_code:{response_code}".format(app_name=app_name,response_code=response_code))
            if response_code != 200:
                raise RuntimeError("scan_process_log: ERROR in data scan in PAGINATION Section, as response_code is not Equal to 200 ")
            
            logger.info("{app_name}:Current Phase of Pagination ,Number of records:{recs}".format(app_name=app_name,recs=len(response['Items'])))
            data.extend(response['Items'])
        
        records = data #response['Items']
        logger.info("{app_name}: records:{records}".format(app_name=app_name, records=records))
        logger.info("{app_name}: Number of records:{nrecords}".format(app_name=app_name, nrecords=len(records)))
        return response_code, records
    
    
    response_code, records = scan_full_process_log()
    
    logger.info("{app_name}: response_code:{response_code}, records returned: {records}".format(app_name=app_name, response_code=response_code,records=len(records)))
    
    # Create a DataFrame from the JSON records with the specified schema
    process_log_df = spark.createDataFrame(records, schema=json_schema).withColumn("gtn_created_ts", expr(""" current_timestamp() """))
    #print("process_log_df.schema:", process_log_df.schema)
    logger.info("{app_name}: process_log_df_schema:{process_log_df_schema}".format(app_name=app_name, process_log_df_schema=process_log_df.schema))
    
    
    
    logger.info("{app_name}: process_log_df Write onto RDS Starting..!!!".format(app_name=app_name))
    
    process_log_df.write \
        .format("jdbc") \
        .mode(v_spark_write_mode) \
        .option("url", url) \
        .option("driver", driver_class) \
        .option("dbtable", v_target_table_name) \
        .option("user", username) \
        .option("password", password) \
        .save()
    
    logger.info("{app_name}: process_log_df Write onto RDS copleted..!!!".format(app_name=app_name))

except Exception as e1:
    v_error=str(e1)
    logger.info("{app_name}: Got some exception, details of the error:{error}".format(app_name=app_name,error=v_error))
    utility_modules.message_content(error_update_items,v_error,v_layer_type,v_env)
    raise e1


job.commit()
