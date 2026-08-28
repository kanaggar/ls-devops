import sys
import psycopg2
from awsglue.utils import getResolvedOptions
import datetime
import logging
import boto3
import utility_modules
import pyspark.sql.functions as F
from pyspark.sql.functions import to_date
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.dynamicframe import DynamicFrame, DynamicFrameReader, DynamicFrameWriter, DynamicFrameCollection
from awsglue.job import Job
import pandas as pd
from tempfile import NamedTemporaryFile
from boto3.dynamodb.conditions import Key, Attr
from paramiko import SSHClient, AutoAddPolicy
import zipfile
from io import BytesIO

args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','SSM_PARAMETER_NAME','config_key'])

v_config_key = args['config_key']

## Logger Stuff ##
logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.info("TESTING check..!!")

glue_client = boto3.client('glue')

sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)

#define S3 resource
s3_resource = boto3.resource('s3')

#define S3 client
s3_client = boto3.client('s3')

def get_running_job_id(job_name):
    session = boto3.session.Session()
    glue_client = session.client('glue')
    try:
        response = glue_client.get_job_runs(JobName=job_name)
        for res in response['JobRuns']:
            print("Job Run id is:"+res.get("Id"))
            print("status is:"+res.get("JobRunState"))
            if res.get("JobRunState") == "RUNNING":
                return res.get("Id")
        else:
            return None
    except ClientError as e:
        raise Exception("boto3 client error in get_status_of_job_all_runs: {}".format(e))
    except Exception as e:
        raise Exception("Unexpected error in get_status_of_job_all_runs: {}".format(e))
        

def connect_to_redshift(dbname, host, user, port=5439, **kwargs):
    global connect, cursor
    connect = psycopg2.connect(dbname=dbname,
                               host=host,
                               port=port,
                               user=user,
                               **kwargs)

    cursor = connect.cursor()

def getting_schema(table_name,url_connect,redshift_username,redshift_password):
    sql_query = f"select * from {table_name}"
    print(f"Fetching schema for the table {table_name}")
    schema_df = spark.read.format("jdbc") \
        .option("inferSchema", "true") \
        .option("url", url_connect) \
        .option("user", redshift_username) \
        .option("password", redshift_password) \
        .option("query", sql_query) \
        .load()
    print(f"Printing schema for {table_name} the database:")
    schema_df.printSchema()
    schema_for_table = schema_df
    return schema_for_table

def get_filenames(s3_bucket_name,target_s3_path):
    print("checking s3 for objects")
    result = s3_client.list_objects_v2(Bucket=s3_bucket_name, Prefix=target_s3_path)
    print(result)
    filenames=''
    for item in result['Contents']:
        files = item['Key']
        print("file: ", files)
        filenames=filenames+files   #optional if you have more filefolders to got through.
    return filenames


def zip_file(s3_bucket, temp_csv_path, zip_file_name):
    """Download CSV from S3, zip it, and return zip data as BytesIO."""
    # List objects in the temporary CSV path in S3
    response = s3_client.list_objects_v2(Bucket=s3_bucket, Prefix=temp_csv_path)
    csv_file_key = next(obj['Key'] for obj in response['Contents'] if obj['Key'].endswith('.csv'))
    print("listed csv files")

    # Download the CSV file from S3
    csv_buffer = BytesIO()
    s3_client.download_fileobj(s3_bucket, csv_file_key, csv_buffer)
    csv_buffer.seek(0)
    print("File content is ready")

    # Zip the CSV data in memory
    zip_buffer = BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        zip_file.writestr(zip_file_name, csv_buffer.getvalue())

    zip_buffer.seek(0)
    return zip_buffer

    
def create_csv_file(v_config_key):

    ###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
    output_data_count=0
    v_key_val,v_raw_ingest_start_time,v_zone,app_name="NA","NA","NA","NA"
    v_error = ""
    v_layer_type = "REDSHIFT_PROC_CALL"
    print("v_config_key :", v_config_key)
    redshift_update_items = {'id_key': v_config_key, 'glue_redshift_job_id': v_config_key, 'glue_redshift_job_run_id': 'NA','app_name': 'NA',
                        'glue_wf_name': 'NA', 'procedure_to_call': 'NA', 'target_table_name': 'NA'}

    ############################################################################################################################################
    
    try:
    
        v_env=args['ENV'].lower().strip()
        print("v_env=",v_env)
        AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV = utility_modules.get_aws_paramteres(v_env)
        
        ######################################################################################################
        current_ts = datetime.datetime.now()
        v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day
        current_ts_formatted2=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        ######################################################################################################
                
        response = utility_modules.scan_dynamo_config_by_key(v_config_key)
        response_code=response['ResponseMetadata']['HTTPStatusCode']
        if response_code != 200:
            raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))
        
        config_records=response['Items']
        if len(config_records) != 1:
            raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))
        
        
        config_record=config_records[0]
        app_name = config_record["app_name"]
        override_output_table = config_record["override_output_table"]
        pullthrough_tableau_table = config_record["pullthrough_tableau_table"]
        file_name = config_record["file_name"]
        s3_bucket_name = config_record["s3_bucket_name"].format(ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        target_s3_path = config_record["target_s3_path"]
        sftp_target_location = config_record["sftp_target_location"]
        
        try: v_glue_wf_name = config_record['glue_wf_name']
        except Exception: v_glue_wf_name="NA"
        
        job_id = args['JOB_NAME']
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
        
        job_run_id=get_running_job_id(job_id)
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))
        
        
        redshift_update_items['glue_redshift_job_id']= job_id
        redshift_update_items['glue_redshift_job_run_id']= job_run_id
        redshift_update_items['app_name']= app_name
        redshift_update_items['glue_wf_name']= v_glue_wf_name
        
        
        secret_name = config_record["secret_name"].format(ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        region_name = config_record["secret_region_name"].format(ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        v_data_source = config_record["source"]
        v_ingestion_subject = config_record["ingestion_subject"]
        v_ingestion_subject = config_record["ingestion_subject"]
        v_ingestion_subject = config_record["ingestion_subject"]

        v_zone=config_record["processing_zone"] 
        
        logger.info("{app_name}: Starting the pyshell Job in Glue".format(app_name=app_name))
        
        logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))

        username, password = utility_modules.get_secret(secret_name)
        logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))
        
        logger.info("{app_name}: Starting SSM Fetch".format(app_name=app_name))
        v_ssm_parameter_name = args['SSM_PARAMETER_NAME']
        host, dbname, port = utility_modules.ssm_parameter_name(v_ssm_parameter_name)
        logger.info("{app_name}: Ending SSM Fetch".format(app_name=app_name))
        ######################################################################################################
        
        v_key_val="{}-{}-{}".format(v_data_source,v_ingestion_subject.lower(),current_ts_formatted2)
        logger.info("{app_name}: v_key_val=[{v_key_val}]".format(app_name=app_name, v_key_val=v_key_val))
        
        params_dict={'data_source': v_data_source,'ingestion_subject': v_ingestion_subject.lower(),'job_id': job_id,'job_run_id': job_run_id}    
        metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(params_dict)
        #print("1: ",metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time)
        logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(app_name=app_name,metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))
        
        response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
        #print("2: ",response_code)
        logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,response_code=response_code))

        url_connect = f"jdbc:redshift://{host}:{port}/{dbname}"
        
        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
       
        
        # MAIN FUNCTIONALITY HERE
        
        global len_col
        len_col=[]

        df_override_output= getting_schema(override_output_table,url_connect,username,password) 
        df_override_output.coalesce(1).write.option("header", "true").mode('overwrite').csv("s3://{}/{}/".format(s3_bucket_name,target_s3_path), sep=',')

        s3_file_name=get_filenames(s3_bucket_name,target_s3_path)

        print(s3_file_name)

        zip_buffer = zip_file(s3_bucket_name, target_s3_path, file_name)
        print("Zip file is ready")


        #Initialize FTP client
        ftp_client = utility_modules.get_ftp_kpmg_conn_privatekey(v_env)
        logger.info("{app_name}: Initialize FTP client completed - {ftp_client}".format(app_name=app_name,ftp_client=ftp_client))
        
        name_without_extension = file_name.split('.')[0]
        sftp_filename = f"{name_without_extension}.zip"

        try:
            print(ftp_client.stat(sftp_target_location + sftp_filename))
            print('file exists')
            ftp_client.remove(sftp_target_location + sftp_filename)
            ftp_client.putfo(zip_buffer, sftp_target_location + sftp_filename)
        except IOError:
            print('copying file')
            ftp_client.putfo(zip_buffer, sftp_target_location + sftp_filename)
        except Exception as e:
            print("Error with sftp :", e)
        
        logger.info("{app_name}: File uploaded to sftp location".format(app_name=app_name))
   
    # MAIN FUNCTIONALITY ENDS HERE
    
    except Exception as e:
        v_error=str(e)
        v_output_path=""
        output_data_count=0
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name,v_error=v_error))


    ############################################### POST-PROCESS LOGGING ACTIVITY STARTS #######################################################
    if len(v_error) > 500:
        output_data_count=0
        try:
            v_error_short= v_error.split("Caused by:")[1].split("at ")[0]
        except Exception as e1:
            logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name,e=e1))
            try:
                v_error_short= v_error.split("Trace:")[1].split("Exception:")[1]
            except Exception as e2:
                logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name,e=e1))
                v_error_short=v_error[:500]
    else:
        v_error_short=v_error
        
    
    v_raw_folder_name=file_name
    update_info_dict={'ID-Key':v_key_val,'raw_ingest_start_time':v_raw_ingest_start_time,'raw_folder_Name': v_raw_folder_name,'raw_ingest_errors':v_error_short,'raw_data_count':output_data_count}
    response_code,attribute_changed_value = utility_modules.process_log_updation(update_info_dict,v_zone)
    logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name,response_code=response_code,attribute_changed_value=attribute_changed_value))
    
    if v_error != "":
        #utility_modules.message_content(redshift_update_items, v_error, v_layer_type,v_env)
        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))
   
#Call the main function
create_csv_file(v_config_key)