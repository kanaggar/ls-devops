import sys
import psycopg2
from awsglue.utils import getResolvedOptions
import datetime
import logging
import boto3
import utility_modules
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.styles import Protection
from openpyxl import Workbook
from openpyxl import load_workbook
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import quote_sheetname
from openpyxl.styles import Color, Fill
from openpyxl.cell import Cell
from openpyxl.styles import Font,PatternFill
import pandas as pd
from tempfile import NamedTemporaryFile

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

# Redshift connection function
def connect_to_redshift(dbname, host, user, port=5439, password=None):
    try:
        connection = psycopg2.connect(dbname=dbname, host=host, port=port, user=user, password=password)
        return connection
    except Exception as e:
        logger.error(f"Failed to connect to Redshift: {e}")
        raise

# Fetch data from Redshift and return as Pandas DataFrame
def fetch_data_from_redshift(query, connection):
    try:
        # Execute the query
        cursor = connection.cursor()
        cursor.execute(query)
        columns = [desc[0] for desc in cursor.description]
        data = cursor.fetchall()
        
        # Convert to Pandas DataFrame
        df = pd.DataFrame(data, columns=columns)
        cursor.close()
        return df
    except Exception as e:
        logger.error(f"Error executing query: {e}")
        raise

# Write DataFrame to CSV
def write_df_to_csv(df, file_path):
    try:
        df.to_csv(file_path, index=False)
        logger.info(f"Data written to CSV at {file_path}")
    except Exception as e:
        logger.error(f"Error writing DataFrame to CSV: {e}")
        raise

# Upload file to S3
def upload_file_to_s3(file_path, bucket_name, s3_path):
    try:
        s3_resource.Bucket(bucket_name).upload_file(Filename=file_path, Key=s3_path)
        logger.info(f"File uploaded to S3: {bucket_name}/{s3_path}")
    except Exception as e:
        logger.error(f"Error uploading file to S3: {e}")
        raise

# Upload file to Citrix (FTP server)
def upload_file_to_citrix(file_path, v_env, citrix_target_path, app_name):
    try:
        # Initialize FTP client using the utility function
        ftp_client = utility_modules.get_ftp_server_conn(v_env)
        logger.info("{app_name}: Initialized FTP client - {ftp_client}".format(app_name=app_name, ftp_client=ftp_client))

        # Upload the file via FTP
        with open(file_path, 'rb') as f:
            ftp_client.storbinary(f"STOR {citrix_target_path}{file_path}", f)
        logger.info(f"File uploaded to Citrix: {citrix_target_path}")
        
    except Exception as e:
        logger.error(f"Error uploading file to Citrix: {e}")
        raise
    finally:
        # Close the FTP client connection
        ftp_client.quit()
        logger.info("{app_name}: FTP client connection closed".format(app_name=app_name))

# Main process function
def process_data_and_upload(v_config_key):
    try:
        # Fetch environment-specific configuration (e.g., from DynamoDB or other sources)
        # config = utility_modules.get_configuration(v_config_key)  # Assuming this returns a dict
        # logger.info(f"Configuration for {v_config_key}: {config}")
        
        ###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
        output_data_count=0
        v_key_val,v_raw_ingest_start_time,v_zone,app_name="NA","NA","NA","NA"
        v_error = ""
        v_layer_type = "REDSHIFT_PROC_CALL"
        print("v_config_key :", v_config_key)
        redshift_update_items = {'id_key': v_config_key, 'glue_redshift_job_id': v_config_key, 'glue_redshift_job_run_id': 'NA','app_name': 'NA','glue_wf_name': 'NA', 'procedure_to_call': 'NA', 'target_table_name': 'NA'}
        
        ############################################################################################################################################
        v_env=args['ENV'].lower().strip()
        print("v_env=",v_env)
        AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV = utility_modules.get_aws_paramteres(v_env)
        
        ######################################################################################################
        current_ts = datetime.datetime.now()
        v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day
        current_ts_formatted2=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        ######################################################################################################
        
        response = utility_modules.scan_dynamo_config_by_key(v_config_key)
        logger.info(f"DynamoDB response: {response}")  # Log the response to inspect the data
        response_code = response['ResponseMetadata']['HTTPStatusCode']
        
        if response_code != 200:
            raise ValueError(f"scan_dynamo_config_by_key fetch has failed for v_config_key={v_config_key}")
        
        config_records = response['Items']
        
        # Handle different response cases:
        if len(config_records) == 0:
            logger.error(f"No records found for v_config_key={v_config_key}")
            raise ValueError(f"No records found for v_config_key={v_config_key}")
        elif len(config_records) > 1:
            logger.warning(f"More than one config record found for v_config_key={v_config_key}. Using the first one.")
        
        config_record = config_records[0]  # Proceed with the first record if there are multiple

        app_name = config_record["app_name"]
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
        v_zone=config_record["processing_zone"] 
        
        logger.info("{app_name}: Starting the pyshell Job in Glue".format(app_name=app_name)) 
        
        # Redshift connection details
        logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))
        redshift_user, redshift_password = utility_modules.get_secret(secret_name)
        logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))
        
        logger.info("{app_name}: Starting SSM Fetch".format(app_name=app_name))
        v_ssm_parameter_name = args['SSM_PARAMETER_NAME']
        redshift_host, redshift_dbname, redshift_port = utility_modules.ssm_parameter_name(v_ssm_parameter_name)
        logger.info("{app_name}: Ending SSM Fetch".format(app_name=app_name))

        ############################################## PRE-PROCESS LOGGING ACTIVITY STARTS ########################################################
        
        v_key_val="{}-{}-{}".format(v_data_source,v_ingestion_subject.lower(),current_ts_formatted2)
        logger.info("{app_name}: v_key_val=[{v_key_val}]".format(app_name=app_name, v_key_val=v_key_val))
        
        params_dict={'data_source': v_data_source,'ingestion_subject': v_ingestion_subject.lower(),'job_id': job_id,'job_run_id': job_run_id}    
        metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(params_dict)
        #print("1: ",metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time)
        logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(app_name=app_name,metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))
        
        response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
        #print("2: ",response_code)
        logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,response_code=response_code))
        
        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
        
        # Connect to Redshift
        connection = connect_to_redshift(redshift_dbname, redshift_host, redshift_user, redshift_port, redshift_password)

        # SQL query to execute (This could be dynamic based on v_config_key)
        query =  config_record["query"]   # Example query

        # Fetch data from Redshift
        df = fetch_data_from_redshift(query, connection)
        
        # Save the data to a temporary CSV file
        with NamedTemporaryFile() as tmp:
            file_path = '/tmp/{}'.format(file_name)
            write_df_to_csv(df, file_path)

        # Upload the CSV to S3
        s3_bucket_name = config_record['s3_bucket_name'].format(ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        s3_path = f"{target_s3_path}{file_path}"  # Path in S3
        print("s3_path=",s3_path)
        upload_file_to_s3(file_path, s3_bucket_name, s3_path)

        # Set the target path on the FTP server
        citrix_target_path = f"{sftp_target_location}"
        print("citrix_target_path=",citrix_target_path)
        print("file_path=",file_path)
        
        # Upload the file to Citrix using the utility function
        upload_file_to_citrix(file_path, v_env, citrix_target_path, app_name)

    except Exception as e:
        v_error=str(e)
        v_output_path=""
        output_data_count=0
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name,v_error=v_error))
        logger.error(f"Error in processing: {e}")
        raise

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

# Trigger the main function with v_config_key (as needed)
# if __name__ == "__main__":
    # v_config_key = sys.argv[1]  # Assume this is passed as an argument
    # process_data_and_upload(v_config_key)
process_data_and_upload(v_config_key)