import json
import sys
from awsglue.utils import getResolvedOptions
import datetime
from tempfile import NamedTemporaryFile
import utility_modules
import logging
import boto3
import csv
import time

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME'])

s3_client = boto3.client('s3')

def data_fetch(v_config_key):

    ###################################### ERROR LOGGING DICTIONARY FORMATION, WITH USEFUL DATA  ##############################################
    v_env = args['ENV']
    output_data_count = 0
    v_key_val, v_raw_ingest_start_time, v_zone, app_name = "NA", "NA", "NA", "NA"
    v_error = ""
    v_raw_folder_name = ""
    v_layer_type = "DB_RAW"
    raw_update_items = {'id_key': v_config_key, 'glue_ingest_job_id': 'NA', 'glue_ingest_job_run_id': 'NA', 'app_name': 'NA',
                        'glue_wf_name': 'NA', 'raw_ingestion_output_path': 'NA', 'incremental_fetch_expr': 'NA', 'current_query_being_run': 'NA'}
    ############################################################################################################################################
    try:
        AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)
        
        response = utility_modules.scan_dynamo_config_by_key(v_config_key)
        response_code = response['ResponseMetadata']['HTTPStatusCode']
        if response_code != 200:
            raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))
        
        config_records = response['Items']
        if len(config_records) != 1:
            raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))
            
        config_record = config_records[0]
        app_name = config_record["app_name"]
        v_data_source = config_record["source"]
        v_ingestion_subject = config_record["ingestion_subject"]
        v_zone = config_record["processing_zone"]
        v_outbound_bucket_name = config_record["outbound_bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        v_outbound_path = config_record["outbound_path"]
        v_outbound_file_name = config_record["outbound_file_name"]
        v_logs_bucket_name = config_record["logs_bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        v_logs_path = config_record["logs_path"]
        v_logs_file_name = config_record["logs_file_name"]
        v_entity_name = config_record["entity_name"]
        v_secret_name = config_record["secret_name"].format(ENV=ENV)
        #retry parameter
        v_retry_param = 1

        try: v_glue_wf_name = config_record['glue_wf_name'].format(ENV=ENV)
        except Exception: v_glue_wf_name = "NA"

        raw_update_items['app_name'] = app_name
        raw_update_items['glue_wf_name'] = v_glue_wf_name

        logger.info("{app_name}: Master Job starting..for config-Key: {v_config_key} ".format(app_name=app_name, v_config_key=v_config_key))

        ############################################### PRE-PROCESS LOGGING ACTIVITY STARTS #######################################################
        
        job_id = args['JOB_NAME']
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
        job_run_id = utility_modules.get_glue_job_run_id(job_id)
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))

        raw_update_items['glue_ingest_job_id'] = job_id
        raw_update_items['glue_ingest_job_run_id'] = job_run_id

        current_ts = datetime.datetime.now()
        v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day
        current_ts_formatted = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        logger.info("current_ts_formatted:{}".format(current_ts_formatted))
        current_ts_formatted2 = str(current_ts.strftime('%Y%m%d%H%M%S'))
        logger.info("current_ts_formatted2:{}".format(current_ts_formatted2))
        logger.info("{app_name}: v_year,v_month,v_day are [{v_year},{v_month},{v_day}]".format(app_name=app_name, v_year=v_year, v_month=v_month, v_day=v_day))
        
        ######################################################################################################
        v_key_val = "{}-{}-{}".format(v_data_source, v_ingestion_subject, current_ts_formatted2)
        logger.info("{app_name}: v_key_val=[{v_key_val}]".format(app_name=app_name, v_key_val=v_key_val))                                                                                    
        
        params_dict = {'data_source': v_data_source, 'ingestion_subject': v_ingestion_subject, 'job_id': job_id, 'job_run_id': job_run_id}
        
        metadata_initial_insert_dict_formed, v_key_val, v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(params_dict)
        logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(app_name=app_name, metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))
        
        response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
        logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name, response_code=response_code))
        
        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################    
        
        v_output_file_name = "{}/{}".format(v_outbound_path, v_outbound_file_name)
        logger.info("{app_name}: Final Bucket Name to load to salesforce:{v_outbound_bucket_name}".format(app_name=app_name, v_outbound_bucket_name=v_outbound_bucket_name))
        logger.info("{app_name}: Final File Name to load to salesforce:{v_output_file_name}".format(app_name=app_name, v_output_file_name=v_output_file_name))
        
        #############################################CLEAN UP THE OLD LOGS AND FILES ############################

        # Create a reusable Paginator
        paginator = s3_client.get_paginator('list_objects_v2')

        # Create a PageIterator from the Paginator
        page_iterator = paginator.paginate(Bucket=v_logs_bucket_name, Prefix=v_logs_path+'/')

        # Iterate through each page
        for page in page_iterator:
            # Check if the page has 'Contents' key (objects listed in the page)
            if 'Contents' in page:
                for obj in page['Contents']:
                    # Delete the object
                    logger.info("{app_name}: Deleted object {obj_name} from bucket {v_logs_bucket_name}".format(app_name=app_name,obj_name=obj['Key'],v_logs_bucket_name=v_logs_bucket_name))
                    s3_client.delete_object(Bucket=v_logs_bucket_name, Key=obj['Key'])
                    
        logger.info("{app_name}: Deleted all logs from bucket {v_logs_bucket_name}".format(app_name=app_name,v_logs_bucket_name=v_logs_bucket_name))

        # Create a PageIterator from the Paginator
        page_iterator = paginator.paginate(Bucket=v_outbound_bucket_name, Prefix=v_outbound_path+'/')

        # Iterate through each page
        for page in page_iterator:
            # Check if the page has 'Contents' key (objects listed in the page)
            if 'Contents' in page:
                for obj in page['Contents']:
                    if obj['Key'] == v_outbound_path+'/'+v_outbound_file_name:
                        logger.info("{app_name}: Skipping delete of main object {obj_name} from bucket {v_outbound_bucket_name}".format(app_name=app_name,obj_name=obj['Key'],v_outbound_bucket_name=v_outbound_bucket_name))
                        continue
                    # Delete the object
                    logger.info("{app_name}: Deleted object {obj_name} from bucket {v_outbound_bucket_name}".format(app_name=app_name,obj_name=obj['Key'],v_outbound_bucket_name=v_outbound_bucket_name))
                    s3_client.delete_object(Bucket=v_outbound_bucket_name, Key=obj['Key'])
        logger.info("{app_name}: Deleted all old files from bucket {v_outbound_bucket_name}".format(app_name=app_name,v_outbound_bucket_name=v_outbound_bucket_name))
        
        ######################################################################################################
        logger.info("{app_name}: Calling utility function to upload data to Salesforce".format(app_name=app_name))

        response_data = utility_modules.update_bulk2_salesforce_data(v_outbound_bucket_name, v_output_file_name, v_entity_name, v_secret_name)
        logger.info("{app_name}: Result response is {response_data} and type is {response_data_type}".format(app_name=app_name, response_data=response_data,response_data_type=type(response_data)))

        while response_data[0].get('numberRecordsFailed') > 0 and v_retry_param < 10:
            logger.info("{app_name}: Encountered Failures while updating to Salesforce".format(app_name=app_name))

            #Retry logic
            logger.info("{app_name}: Retrying bulk update for failed records. Retry attempt: {v_retry_param}".format(app_name=app_name, v_retry_param=str(v_retry_param)))
            
            #Fetch Salesforce job run id for this update
            sf_job_run_id=response_data[0].get('job_id')
            logger.info("{app_name}: Salesforce JOBID for the run is {sf_job_run_id}".format(app_name=app_name,sf_job_run_id=sf_job_run_id))

            #Get failed records in a log
            failure_data = utility_modules.failed_bulk2_salesforce_data(sf_job_run_id, v_entity_name, v_secret_name)

            with NamedTemporaryFile() as tmp:
                failure_log_file = '/tmp/{}'.format("failure_log_file")

            with open(failure_log_file, "w") as file1:
                # Writing data to a file
                file1.write(failure_data)
            logger.info("{app_name}: Wrote failures to a temporary log file".format(app_name=app_name))

            v_final_logs_file_name = "{}/{}".format(v_logs_path, v_logs_file_name+"_"+str(v_retry_param))

            logger.info("{app_name}: Logs Bucket Name to load to salesforce:{v_logs_bucket_name}".format(app_name=app_name, v_logs_bucket_name=v_logs_bucket_name))
            logger.info("{app_name}: Logs File Name to load to salesforce:{v_final_logs_file_name}".format(app_name=app_name, v_final_logs_file_name=v_final_logs_file_name))

            s3_client.upload_file(failure_log_file,v_logs_bucket_name,v_final_logs_file_name)
            
            #Get failed log to temp file
            with NamedTemporaryFile() as tmp:
                temporary_log_filename = '/tmp/{}'.format("csv_temp_file_name")
                s3_client.download_file(v_logs_bucket_name,v_final_logs_file_name,temporary_log_filename)

            #read temp file to recreate failed records
            extracted_data = []
            with open(temporary_log_filename, mode='r', newline='', encoding='utf-8') as file:
                reader = csv.reader(file, delimiter=',', quotechar='"')

                #create list of failed records from log
                for row in reader:
                    if len(row) >= 3:  # Ensure the row has at least 3 columns
                        extracted_data.append(row[2:])  # Append columns starting from the 3rd column onwards

            #Write failed records to a file and upload as "v_output_file_name + v_retry_param" to outbound bucket
            with NamedTemporaryFile() as tmp:
                temporary_output_log_filename = '/tmp/{}'.format("csv_temp_output_file_name")

            with open(temporary_output_log_filename, mode='w', newline='', encoding='utf-8') as outfile:
                writer = csv.writer(outfile, delimiter=',', quotechar='"', quoting=csv.QUOTE_MINIMAL)
                
                for row in extracted_data:
                    writer.writerow(row)

            s3_client.upload_file(temporary_output_log_filename,v_outbound_bucket_name,v_output_file_name+"_"+str(v_retry_param))

            #Call bulk2 update with the new file name
            logger.info("{app_name}: Starting bulk2 update with file name {output_file_retry_file}".format(app_name=app_name, output_file_retry_file=v_output_file_name+"_"+str(v_retry_param)))
            response_data = utility_modules.update_bulk2_salesforce_data(v_outbound_bucket_name, v_output_file_name+"_"+str(v_retry_param), v_entity_name, v_secret_name)
            logger.info("{app_name}: Result response is {response_data} and type is {response_data_type}".format(app_name=app_name, response_data=response_data,response_data_type=type(response_data)))

            #Increment retry attempt
            v_retry_param+=1
        
        if response_data[0].get('numberRecordsFailed') > 0:
            raise Exception("There are errors in the upload to Salesforce after all retries. Refer failure log files in in bucket: {v_logs_bucket_name}".format(v_logs_bucket_name=v_logs_bucket_name))

        logger.info("{app_name}: Data uploaded to salesforce contact object".format(app_name=app_name))

        ######################################################################################################
    except Exception as e:
        v_error = str(e)
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name, v_error=v_error))

    ############################################### POST-PROCESS LOGGING ACTIVITY STARTS #######################################################
    if len(v_error) > 500:
        output_data_count = 0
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

    update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time, 'raw_folder_name': v_raw_folder_name, 'raw_file_name': v_outbound_file_name, 'raw_ingest_errors': v_error_short}
    response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_zone)
    logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))
    
    if v_error != "":
        utility_modules.message_content(raw_update_items, v_error, v_layer_type, v_env)
        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))
