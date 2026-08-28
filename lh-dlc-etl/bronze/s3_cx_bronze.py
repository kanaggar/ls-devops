import sys
from awsglue.utils import getResolvedOptions
from datetime import datetime
import boto3
import utility_modules
import logging
import re
logger = logging.getLogger()
logger.setLevel(logging.INFO)
handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME'])
def copy_data_to_silver_s3(v_config_key):
    v_env = args['ENV'].lower().strip()
    logger.info("Environment = {v_env}".format(v_env=v_env))
    job_id = args['JOB_NAME']
    logger.info("JOB_ID={job_id}".format(job_id=job_id))
    AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)
    current_ts = datetime.now()
    v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day
    v_process_start_time = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    logger.info("current_ts_formatted = {v_process_start_time}".format(v_process_start_time=v_process_start_time))
    ######################################################################################################
    response = utility_modules.scan_dynamo_config_by_key(v_config_key)
    response_code = response['ResponseMetadata']['HTTPStatusCode']
    if response_code != 200:
        raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))
    config_records = response['Items']
    if len(config_records) != 1:
        raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))
    config_record = config_records[0]
    app_name = config_record["app_name"]
    logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
    job_run_id = utility_modules.get_glue_job_run_id(job_id)
    logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))
    v_data_source = config_record["source"]
    v_ingestion_subject = config_record["ingestion_subject"]
    v_output_file_name = config_record["output_file_name"]
    v_zone = config_record["processing_zone"]
    v_starting_zone = v_zone
    if v_starting_zone.lower() == 'process_start':
        v_end_zone = 'process_end'
    else:
        v_end_zone = v_zone
    #v_base_s3_output_path = config_record["base_s3_output_path"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
    v_output_s3_folder = config_record['output_folder']
    v_source_s3_bucket_name = config_record["src_s3_bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                                         AWS_REGION_NAME=AWS_REGION_NAME)
    v_dest_s3_bucket_name = config_record["dest_s3_bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                                        AWS_REGION_NAME=AWS_REGION_NAME)
    v_process = config_record["RDS_pickup_location"]
    v_source_file_key = config_record["output_file_name"]
    v_dest_s3_path= config_record["dest_s3_path"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                                        AWS_REGION_NAME=AWS_REGION_NAME)
    v_wf_name = config_record["wf_name"].format(ENV=ENV)
    v_error = ""
    v_layer_type = "PROCESS"
    process_update_items = {'id_key': v_config_key,
                            'glue_process_job_id': job_id,
                            'glue_process_job_run_id': job_run_id,
                            'app_name': app_name,
                            'process_folder_name': 'NA',
                            'process_file_name': 'NA',
                            'src_file_name': 'NA',
                            'wf_name': v_wf_name
                            }
    logger.info("{app_name}: Master Job starting for config-Key: {v_config_key} ".format(app_name=app_name, v_config_key=v_config_key))
    logger.info("{app_name}: v_args:{v_args}".format(app_name=app_name, v_args=args))
    v_key_val_pattern = "{}-{}-".format(v_data_source, v_ingestion_subject)
    logger.info("{app_name}: v_key_val_pattern=[{v_key_val_pattern}]".format(app_name=app_name, v_key_val_pattern=v_key_val_pattern))
    response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)
    logger.info("{app_name}: scan_process_log response_code: {response_code} ".format(app_name=app_name, response_code=response_code))
    fetched_records_count = len(records)
    logger.info("{app_name}: Number of config records fetched = {fetched_records_count}".format(app_name=app_name, fetched_records_count=fetched_records_count))
    if fetched_records_count > 0:
        # need to pick up the latest record
        latest_record = records[0]  # by default 1st record
        if fetched_records_count > 1:
            latest_record = max(records, key=lambda x: x['src_create_date'])
        logger.info("{app_name}: Job will continue for record {record}: ".format(app_name=app_name, record=latest_record))
        # create output file path
        v_dynamic_s3_folder = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
        v_final_s3_path = "{}/{}".format(v_output_s3_folder, v_dynamic_s3_folder)
        logger.info("{app_name}: Final S3 output path:{v_final_s3_path}".format(app_name=app_name,
                                                                                    v_final_s3_path=v_final_s3_path))
        v_output_path = "{}/{}".format(v_dest_s3_path, v_final_s3_path)
        logger.info("{app_name}: Output file will be written to: {v_output_path}".format(app_name=app_name,v_output_path=v_output_path))
        v_output_file_key=v_final_s3_path+v_source_file_key
        v_source_file_key=v_final_s3_path+v_source_file_key
        process_update_items['process_folder_name'] = v_output_path
        logger.info("{app_name}: Started Copying the file from Source S3 Bucket".format(app_name=app_name))
        utility_modules.copy_s3_file(v_source_s3_bucket_name, v_source_file_key, v_dest_s3_bucket_name,
                                     v_output_file_key)
        logger.info("{app_name}:File copied from Source S3 location to Bronze layer S3 location".format(app_name=app_name))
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
        v_process_folder_name = v_output_path
        record = latest_record
        v_key_val = record["ID-Key"]
        v_raw_ingest_start_time = record["raw_ingest_start_time"]
        update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                            'raw_folder_name': record['raw_folder_name'], 'glue_process_job_id': job_id,
                            'glue_process_job_run_id': job_run_id, 'process_folder_name': v_process_folder_name,
                            'process_error': v_error_short, 'process_file_name': v_output_file_name,
                            'process_data_count': "", 'process_start_time': v_process_start_time}
        response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
        logger.info("{app_name}: process_log_updation response_code={response_code} & attribute_changed_value={attribute_changed_value}".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))
        if v_error != "":
            utility_modules.message_content(process_update_items, v_error, v_layer_type, v_env)
            raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name, v_error=v_error))
    else:
        ##Sending Warning notification
        v_error = "Warning:Input file not found for processing"
        utility_modules.message_content(process_update_items, v_error, v_layer_type, v_env)
    logger.info("{app_name}: Job completed for config-Key:{v_config_key}".format(app_name=app_name,v_config_key=v_config_key))
def copy_data_to_bronze_s3(v_config_key):
    global v_source_file_key
    v_env = args['ENV']
    output_data_count = 0
    v_key_val, v_raw_ingest_start_time, v_zone, app_name = "NA", "NA", "NA", "NA"
    v_error = ""
    v_raw_folder_name = ""
    v_layer_type = "DB_RAW"
    raw_update_items = {'id_key': v_config_key, 'glue_ingest_job_id': 'NA', 'glue_ingest_job_run_id': 'NA',
                        'app_name': 'NA',
                        'glue_wf_name': 'NA', 'raw_ingestion_output_path': 'NA', 'incremental_fetch_expr': 'NA',
                        'current_query_being_run': 'NA'}
    ############################################################################################################################################
    try:
        AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)
        response = utility_modules.scan_dynamo_config_by_key(v_config_key)
        response_code = response['ResponseMetadata']['HTTPStatusCode']
        if response_code != 200:
            raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))
        config_records = response['Items']
        if len(config_records) != 1:
            raise ValueError(
                "scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(
                    config_records))
        config_record = config_records[0]
        app_name = config_record["app_name"]
        v_data_source = config_record["source"]
        v_ingestion_subject = config_record["ingestion_subject"]
        v_zone = config_record["processing_zone"]
        v_sitel_s3_secret_name=config_record["secret_name"].format(ENV=ENV)
        v_raw_s3_path = config_record["raw_s3_path"]
        v_src_s3_path = config_record["src_s3_path"]
        v_file_pattern=re.compile(config_record["file_pattern"])
        v_source_file_key=" "
        # Assuming v_file_pattern is a regular expression pattern
        v_source_s3_bucket_name=config_record["src_s3_bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                                              AWS_REGION_NAME=AWS_REGION_NAME)
        v_dest_s3_bucket_name = config_record["dest_s3_bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                                              AWS_REGION_NAME=AWS_REGION_NAME)
        v_source_bucket_name= config_record["s3_bucket_name"]
        access_key, secret_key = utility_modules.get_s3_conn(v_env, v_sitel_s3_secret_name)
        source_s3 = boto3.client('s3', aws_access_key_id=access_key, aws_secret_access_key=secret_key)
        destination_s3 = boto3.client('s3')
        objects = source_s3.list_objects_v2(Bucket=v_source_bucket_name)
        if 'Contents' in objects:
            # Copy each object from the source to the destination bucket
            for obj in objects['Contents']:
                key = obj['Key']
                if v_file_pattern.match(key) and key.endswith('.csv') and '/' not in key[len(v_source_bucket_name) + 1:]:
                    source_object = {'Bucket': v_source_bucket_name, 'Key': key}
                    response = source_s3.get_object(Bucket=v_source_bucket_name, Key=key)
                    destination_s3.put_object(Bucket=v_source_s3_bucket_name, Key=v_src_s3_path+'/'+key, Body=response['Body'].read())
                    v_source_file_key=key
                    #print(v_source_file_key)
                    print(f"Object '{key}' copied from '{v_source_bucket_name}' to '{v_source_s3_bucket_name}'")
                    v_error = ''
                    break
                else:
                    # v_is_raw_ingested = 'No'
                    v_error = 'Not Found'
                    print(f"No objects found in '{v_source_bucket_name}'")
        try:
            v_glue_wf_name = config_record['glue_wf_name'].format(ENV=ENV)
        except Exception:
            v_glue_wf_name = "NA"
        raw_update_items['app_name'] = app_name
        raw_update_items['glue_wf_name'] = v_glue_wf_name
        logger.info("{app_name}: Master Job starting..for config-Key: {v_config_key} ".format(app_name=app_name,
                                                                                              v_config_key=v_config_key))
        ############################################### PRE-PROCESS LOGGING ACTIVITY STARTS #######################################################
        job_id = args['JOB_NAME']
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
        job_run_id = utility_modules.get_glue_job_run_id(job_id)
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))
        raw_update_items['glue_ingest_job_id'] = job_id
        raw_update_items['glue_ingest_job_run_id'] = job_run_id
        current_ts = datetime.now()
        v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day
        current_ts_formatted = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        logger.info("current_ts_formatted:{}".format(current_ts_formatted))
        current_ts_formatted2 = str(current_ts.strftime('%Y%m%d%H%M%S'))
        logger.info("current_ts_formatted2:{}".format(current_ts_formatted2))
        logger.info(
            "{app_name}: v_year,v_month,v_day are [{v_year},{v_month},{v_day}]".format(app_name=app_name, v_year=v_year,
                                                                                       v_month=v_month, v_day=v_day))
        ######################################################################################################
        v_key_val = "{}-{}-{}".format(v_data_source, v_ingestion_subject, current_ts_formatted2)
        logger.info("{app_name}: v_key_val=[{v_key_val}]".format(app_name=app_name, v_key_val=v_key_val))
        params_dict = {'data_source': v_data_source, 'ingestion_subject': v_ingestion_subject, 'job_id': job_id,
                       'job_run_id': job_run_id}
        metadata_initial_insert_dict_formed, v_key_val, v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(
            params_dict)
        logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(
            app_name=app_name, metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))
        response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
        logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,
                                                                                               response_code=response_code))
        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
        v_target_s3_path = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
        logger.info("{app_name}: Partition value:{v_target_s3_path}".format(app_name=app_name,
                                                                            v_target_s3_path=v_target_s3_path))
        v_final_s3_path = "{}/{}".format(v_raw_s3_path, v_target_s3_path)
        logger.info("{app_name}: Final S3 output path:{v_final_s3_path}".format(app_name=app_name,
                                                                                v_final_s3_path=v_final_s3_path))
        v_raw_folder_name = "s3://{}/{}".format(v_dest_s3_bucket_name, v_final_s3_path)
        logger.info("{app_name}: Raw S3 output folder name:{v_raw_folder_name}".format(app_name=app_name,
                                                                                       v_raw_folder_name=v_raw_folder_name))
        v_output_file_name = v_final_s3_path + v_source_file_key
        v_output_path = "s3://{}/{}".format(v_dest_s3_bucket_name, v_output_file_name)
        v_source_file_path=v_src_s3_path+"/"+v_source_file_key
        print(v_source_file_path)
        if v_error != 'Not Found':
            logger.info("{app_name}: Started Copying the file from Source S3 Bucket".format(app_name=app_name))
            utility_modules.copy_s3_file(v_source_s3_bucket_name,v_source_file_path,v_dest_s3_bucket_name,v_output_file_name)
            logger.info("{app_name}:File copied from Source S3 location to Bronze layer S3 location".format(app_name=app_name))
        ######################################################################################################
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
    update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                        'raw_folder_name': v_raw_folder_name, 'raw_file_name': v_source_file_key,
                        'raw_ingest_errors': v_error_short}
    response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_zone)
    if v_error == 'Not Found':
        v_error = ''
    logger.info(
        "{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(
            app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))
    if v_error != "":
        #utility_modules.message_content(raw_update_items, v_error, v_layer_type, v_env)
        raise RuntimeError(
            "{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,
                                                                                                   v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,
                                                                                        v_config_key=v_config_key))