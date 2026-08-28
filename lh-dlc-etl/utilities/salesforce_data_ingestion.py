import json
import sys
from awsglue.utils import getResolvedOptions
import datetime

import utility_modules
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME'])


def data_fetch(v_config_key):

    ###################################### ERROR LOGGING DICTIONARY FORMATION, WITH USEFUL DATA  ##############################################
    v_env = args['ENV']
    output_data_count = 0
    v_key_val, v_raw_ingest_start_time, v_zone, app_name = "NA", "NA", "NA", "NA"
    v_error = ""
    v_raw_folder_name = ""
    v_file_name = ""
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
        v_raw_s3_bucket_name = config_record["raw_s3_bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        v_raw_s3_path = config_record["raw_s3_path"]
        v_file_name = config_record["file_name"]
        v_query = config_record["query"]
        v_entity_name = config_record["entity_name"]
        v_secret_name = config_record["secret_name"].format(ENV=ENV)

        try: v_glue_wf_name = config_record['glue_wf_name'].format(ENV=ENV)
        except Exception: v_glue_wf_name = "NA"

        raw_update_items['app_name'] = app_name
        raw_update_items['glue_wf_name'] = v_glue_wf_name

        print("2. v_query=",v_query)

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
        v_target_s3_path = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
        logger.info("{app_name}: Partition value:{v_target_s3_path}".format(app_name=app_name, v_target_s3_path=v_target_s3_path))

        v_final_s3_path = "{}/{}".format(v_raw_s3_path, v_target_s3_path)
        logger.info("{app_name}: Final S3 output path:{v_final_s3_path}".format(app_name=app_name, v_final_s3_path=v_final_s3_path))

        v_raw_folder_name = "s3://{}/{}".format(v_raw_s3_bucket_name, v_final_s3_path)
        logger.info("{app_name}: Raw S3 output folder name:{v_raw_folder_name}".format(app_name=app_name, v_raw_folder_name=v_raw_folder_name))

        v_output_file_name = v_final_s3_path + v_file_name
        v_output_path = "s3://{}/{}".format(v_raw_s3_bucket_name, v_output_file_name)
        ######################################################################################################
        logger.info("{app_name}: Source data would be Fetched using Query: {v_query}".format(app_name=app_name, v_query=v_query))
        logger.info("{app_name}: Starting Source data Fetch".format(app_name=app_name))
        raw_update_items['current_query_being_run'] = v_query
        response_data = utility_modules.get_bulk_salesforce_data(v_query, v_entity_name, v_secret_name)
        logger.info("{app_name}: Data pulled from salesforce location".format(app_name=app_name))

        # Convert response_data to JSON string
        json_string = json.dumps(response_data)
        utility_modules.write_bulk_file_to_s3(v_raw_s3_bucket_name, v_output_file_name, json_string.encode('utf-8'))
        logger.info("{app_name}: Data written to s3 location:{v_output_path}".format(app_name=app_name, v_output_path=v_output_path))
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

    update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time, 'raw_folder_name': v_raw_folder_name, 'raw_file_name': v_file_name, 'raw_ingest_errors': v_error_short}
    response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_zone)
    logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))
    
    if v_error != "":
        utility_modules.message_content(raw_update_items, v_error, v_layer_type, v_env)
        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))



def get_salesforce_data_api(v_config_key):

    ###################################### ERROR LOGGING DICTIONARY FORMATION, WITH USEFUL DATA  ##############################################
    v_env = args['ENV']
    output_data_count = 0
    v_key_val, v_raw_ingest_start_time, v_zone, app_name = "NA", "NA", "NA", "NA"
    v_error = ""
    v_raw_folder_name = ""
    v_file_name = ""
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
        v_raw_s3_bucket_name = config_record["raw_s3_bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        v_raw_s3_path = config_record["raw_s3_path"]
        v_file_name = config_record["file_name"]
        v_query = config_record["query"]
        #v_entity_name = config_record["entity_name"]
        v_secret_name = config_record["secret_name"].format(ENV=ENV)


        try: v_glue_wf_name = config_record['glue_wf_name'].format(ENV=ENV)
        except Exception: v_glue_wf_name = "NA"

        raw_update_items['app_name'] = app_name
        raw_update_items['glue_wf_name'] = v_glue_wf_name

        print("2. v_query=",v_query)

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
        v_target_s3_path = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
        logger.info("{app_name}: Partition value:{v_target_s3_path}".format(app_name=app_name, v_target_s3_path=v_target_s3_path))

        v_final_s3_path = "{}/{}".format(v_raw_s3_path, v_target_s3_path)
        logger.info("{app_name}: Final S3 output path:{v_final_s3_path}".format(app_name=app_name, v_final_s3_path=v_final_s3_path))

        v_raw_folder_name = "s3://{}/{}".format(v_raw_s3_bucket_name, v_final_s3_path)
        logger.info("{app_name}: Raw S3 output folder name:{v_raw_folder_name}".format(app_name=app_name, v_raw_folder_name=v_raw_folder_name))

        v_output_file_name = v_final_s3_path + v_file_name
        v_output_path = "s3://{}/{}".format(v_raw_s3_bucket_name, v_output_file_name)
        ######################################################################################################
        logger.info("{app_name}: Source data would be Fetched using Query: {v_query}".format(app_name=app_name, v_query=v_query))
        logger.info("{app_name}: Starting Source data Fetch".format(app_name=app_name))
        raw_update_items['current_query_being_run'] = v_query
        response_data = utility_modules.get_salesforce_data(v_query, v_secret_name)
        logger.info("{app_name}: Data pulled from salesforce location".format(app_name=app_name))

        # Convert response_data to JSON string
        json_string = json.dumps(response_data)
        utility_modules.write_bulk_file_to_s3(v_raw_s3_bucket_name, v_output_file_name, json_string.encode('utf-8'))
        logger.info("{app_name}: Data written to s3 location:{v_output_path}".format(app_name=app_name, v_output_path=v_output_path))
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

    update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time, 'raw_folder_name': v_raw_folder_name, 'raw_file_name': v_file_name, 'raw_ingest_errors': v_error_short}
    response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_zone)
    logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))
    
    if v_error != "":
        utility_modules.message_content(raw_update_items, v_error, v_layer_type, v_env)
        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))
