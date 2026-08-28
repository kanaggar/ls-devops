import sys
import logging
from datetime import datetime
from io import BytesIO
from re import compile
from awsglue.utils import getResolvedOptions
import utility_modules
from datetime import datetime
import re
import sys
from io import BytesIO

  

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

#############################################################################################
#############################################################
def get_s3_conn(env, v_s3_secret_name):
    secret_name = v_s3_secret_name.replace('<env>', env)
    s3_conn_dtls = get_secret_by_name(secret_name)
    access_key = s3_conn_dtls['AccessKey']
    secret_key = s3_conn_dtls['SecretKey']
    return access_key,secret_key
#############################################################
#############################################################

def ftp_dlc_files_dtls(sftp_server, file_path, file_pattern):
    print("file_path: {}".format(file_path))
    sftp_server.cwd(file_path)
    
    # List all files in the directory
    all_files = sftp_server.nlst()
    print("All files in directory: {}".format(all_files))
    
    # Compile the regular expression pattern
    file_pattern_name = re.compile(file_pattern)
    
    # Filter files matching the pattern
    sftp_file_list_path = [f for f in all_files if file_pattern_name.match(f)]
    print("Filtered files matching pattern '{}': {}".format(file_pattern, sftp_file_list_path))
############################################################
    # Create a dictionary of file paths
    sftp_file_path = {}
    inc = 0
    for file_name in sftp_file_list_path:
        sftp_full_path = "{},{}".format(file_path, file_name)
        inc += 1
        folder_name = file_name.split('.')[0]
        sftp_file_path[folder_name + "~" + str(inc)] = sftp_full_path
    
    return sftp_file_path


######################################################################################################
def citrix_to_s3(v_config_key):
    start_timestamp = datetime.today().strftime("%Y-%m-%d-%H:%M:%S")


    current_ts = datetime.now()
    v_year, v_month, v_day =current_ts.year, current_ts.month, current_ts.day
    current_ts_formatted2 = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    v_process_start_time = current_ts_formatted2
    current_ts_formatted = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    logger.info("current_ts_formatted=", current_ts_formatted)
    ######################################################################################################
    app_name = ''
    v_error = ''
    v_error_short = ''
    v_is_raw_ingested = 'No'
    v_raw_folder_name = ''
    v_file_size = 0
    v_layer_type = "RAW"
    v_end_zone = 'na'
    v_id_key = 'NA'
    insert_flag = False
    notification_update_items = {'id_key': 'NA', 'glue_ingest_job_id': 'NA', 'glue_ingest_job_run_id': 'NA',
                                 'app_name': 'NA', 'wf_name': 'NA', 'src_file_name': 'NA'}

    try:
        args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
        v_env = args['ENV'].lower().strip()
        logger.info("v_env={}".format(v_env))

        v_config_key = args['config_key']
        notification_update_items['id_key'] = v_config_key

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
        notification_update_items['app_name'] = app_name

        job_id = args['JOB_NAME']
        notification_update_items['glue_ingest_job_id'] = job_id
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
        v_job_run_id = utility_modules.get_glue_job_run_id(job_id)
        notification_update_items['glue_ingest_job_run_id'] = v_job_run_id
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=v_job_run_id))

        v_citrix_source_location = config_record["citrix_source_location"]
        #####################################################################
       
        try:
            v_citrix_archive_location = config_record['citrix_archive_location']
        except Exception:
            v_citrix_archive_location = ""
        v_data_source = config_record["source"]
        
        try:
            v_is_archive = config_record['is_archive']
        except Exception:
            v_is_archive = ""
        
        ####################################################################
        
        v_ingestion_subject = config_record["ingestion_subject"]
        v_raw_s3_bucket_name = config_record["raw_s3_bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                                          AWS_REGION_NAME=AWS_REGION_NAME)
        v_raw_s3_path = config_record["raw_s3_path"]
        v_file_pattern = config_record["file_pattern"]
        v_zone = config_record["processing_zone"]

        notification_update_items['wf_name'] = config_record["wf_name"].format(ENV=ENV)

        v_starting_zone = v_zone
        if v_starting_zone.lower() == 'raw_start':
            v_end_zone = 'raw_end'
        else:
            v_end_zone = v_zone

        v_target_s3_path = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
        logger.info("{app_name}: Partition value:{v_target_s3_path}".format(app_name=app_name,
                                                                            v_target_s3_path=v_target_s3_path))

        v_final_s3_path = "{}{}".format(v_raw_s3_path, v_target_s3_path)
        logger.info("{app_name}: Final S3 output path:{v_final_s3_path}".format(app_name=app_name,
                                                                                v_final_s3_path=v_final_s3_path))

        v_raw_folder_name = "s3://{}/{}".format(v_raw_s3_bucket_name, v_final_s3_path)
        logger.info("{app_name}: Raw S3 output folder name:{v_raw_folder_name}".format(app_name=app_name,
                                                                                       v_raw_folder_name=v_raw_folder_name))

        logger.info(
            "{app_name}: File pattern:{v_file_pattern}".format(app_name=app_name, v_file_pattern=v_file_pattern))

        s3_path_list = [v_raw_s3_bucket_name + "~" + v_raw_s3_path]
        s3_valid_flg = utility_modules.s3_path_dtls_valid_n_create(s3_path_list)
        logger.info(
            "{app_name}: bucket existence status:{s3_valid_flg}".format(app_name=app_name, s3_valid_flg=s3_valid_flg))

        if not s3_valid_flg:
            error_msg = "S3 bucket name and path not exist,{}-{}".format(v_raw_s3_bucket_name, v_raw_s3_path)
            logger.error("{app_name}: error:{error_msg}".format(app_name=app_name, error_msg=error_msg))
            raise ValueError(error_msg)

        ftp_server = utility_modules.get_ftp_server_conn(v_env)
        logger.info("{app_name}: ftp server connection:{ftp_server}".format(app_name=app_name, ftp_server=ftp_server))

        ################Get all files information fetching from ftp server#######################
        ftp_file_path = ftp_dlc_files_dtls(ftp_server, v_citrix_source_location, v_file_pattern)
        logger.info("{app_name}: ftp file path:{ftp_file_path}".format(app_name=app_name, ftp_file_path=ftp_file_path))

        if len(ftp_file_path) == 0:
            error_msg = "Citrix ftp file list has fetched Zero records, ftp_file_path={}".format(ftp_file_path)
            logger.error("{app_name}: error:{error_msg}".format(app_name=app_name, error_msg=error_msg))
            raise ValueError(error_msg)
        src_file_names = []
        for key, value in ftp_file_path.items():
            ftp_file_list = value.split(",")
            ftp_folder_location = ftp_file_list[0]
            ftp_file_name = ftp_file_list[1]
            notification_update_items['src_file_name'] = src_file_names.append(ftp_file_name)
            file_size = ftp_server.size(ftp_folder_location + ftp_file_name)
            v_file_size = str(file_size) + " bytes"
            ftp_server.cwd(ftp_folder_location)
            v_modified_file_timestamp = utility_modules.get_ftp_file_modified_timestamp(ftp_server, ftp_file_name)
            # v_modified_file_timestamp_str = datetime.strptime(v_modified_file_timestamp, "%Y-%m-%d %H:%M:%S")
            logger.info("{app_name}: modified file timestamp:{v_modified_file_timestamp}".format(app_name=app_name,
                                                                                                 v_modified_file_timestamp=v_modified_file_timestamp))

            ###########using utc time format to fetch the updated files(Delta) in incr #######################
            ftp_server.cwd(ftp_folder_location)
            v_raw_file_name = ftp_file_name
            logger.info("{app_name}: Raw file name:{v_raw_file_name}".format(app_name=app_name,
                                                                             v_raw_file_name=v_raw_file_name))

            v_ingested_file_create_dt = utility_modules.get_ingested_file_last_dt_from_process_log_table(
                ftp_folder_location, ftp_file_name, v_ingestion_subject)
            logger.info(
                "{app_name}: Get last create date from log table:{v_ingested_file_create_dt}".format(app_name=app_name,
                                                                                                     v_ingested_file_create_dt=v_ingested_file_create_dt))

            current_ts_formatted = str(datetime.utcnow().strftime('%Y%m%d%H%M%S%f'))
            v_id_key = "{}-{}-{}".format(v_data_source, v_ingestion_subject, current_ts_formatted)
            logger.info(
                "{app_name}: ID-Key for log record generation:{v_id_key}".format(app_name=app_name, v_id_key=v_id_key))

            ################Prepare log information for insert into lfs-lh-dlc-execution-log dynamodb table#######################
            log_dynamodb_items = {'id_key': v_id_key, 'raw_ingest_start_time': start_timestamp,
                                  'data_source': v_data_source,
                                  'glue_ingest_job_id': job_id, 'glue_ingest_job_run_id': v_job_run_id,
                                  'ingestion_subject': v_ingestion_subject, 'raw_file_name': v_raw_file_name,
                                  'bucket_name': v_raw_s3_bucket_name, 'target_s3_path': v_final_s3_path,
                                  'src_create_date': v_modified_file_timestamp, 'src_file_name': ftp_file_name,
                                  'src_file_path': ftp_folder_location, 'file_size': v_file_size}
            logger.info(
                "{app_name}: Items prepared to insert into log table:{log_dynamodb_items}".format(app_name=app_name,
                                                                                                  log_dynamodb_items=log_dynamodb_items))

            # ingestion logic starts
            v_raw_ingest_errors = ''
            v_src_create_date = ''
            for create_dt_items in v_ingested_file_create_dt:
                v_src_create_date = create_dt_items['src_create_date']
                logger.info("{app_name}: Inside loop source create date:{v_src_create_date}".format(app_name=app_name,
                                                                                                    v_src_create_date=v_src_create_date))
                break

            if not v_src_create_date:
                logger.info("{app_name}: New file ingestion case".format(app_name=app_name))
                s3_ingestion_status, v_raw_ingest_errors = utility_modules.s3_write(ftp_server, ftp_file_name,
                                                                                    v_raw_s3_bucket_name,
                                                                                    v_final_s3_path, v_raw_file_name)

                if not s3_ingestion_status:
                    logger.info("{app_name}: New file ingestion failed".format(app_name=app_name))
                    v_is_raw_ingested = 'No'
                    raise ValueError(v_raw_ingest_errors)
                else:
                    logger.info("{app_name}: New file ingested successfully".format(app_name=app_name))
                    v_is_raw_ingested = 'Yes'

                exec_log_dynamodb_items = utility_modules.prepare_log_info_items(log_dynamodb_items,
                                                                                 v_raw_ingest_errors, v_is_raw_ingested)
                logger.info("{app_name}: Items prepared to insert into log table:{exec_log_dynamodb_items}".format(
                    app_name=app_name, exec_log_dynamodb_items=exec_log_dynamodb_items))

                if s3_ingestion_status:
                    log_error_code = utility_modules.process_log_insertion(exec_log_dynamodb_items)
                    if log_error_code == 'ValidationException':
                        logger.info("{app_name}: Items insertion into log table failed".format(app_name=app_name))
                        raise ValueError("Items insertion into log table failed")
                    else:
                        insert_flag = True
                        logger.info("{app_name}: Items inserted into log table".format(app_name=app_name))
            else:
                v_last_modi_timestamp = datetime.strptime(v_src_create_date, '%Y-%m-%d %H:%M:%S')
                v_file_timestamp = datetime.strptime(v_modified_file_timestamp, '%Y-%m-%d %H:%M:%S')
                if v_file_timestamp > v_last_modi_timestamp:
                    logger.info("{app_name}: Modified file ingestion case".format(app_name=app_name))
                    s3_ingestion_status, v_raw_ingest_errors = utility_modules.s3_write(ftp_server, ftp_file_name,
                                                                                        v_raw_s3_bucket_name,
                                                                                        v_final_s3_path,
                                                                                        v_raw_file_name)
                    if not s3_ingestion_status:
                        logger.info("{app_name}: Modified file ingestion failed".format(app_name=app_name))
                        v_is_raw_ingested = 'No'
                        raise ValueError(v_raw_ingest_errors)
                    else:
                        logger.info("{app_name}: Modified file ingested successfully".format(app_name=app_name))
                        v_is_raw_ingested = 'Yes'

                    exec_log_dynamodb_items = utility_modules.prepare_log_info_items(log_dynamodb_items,
                                                                                     v_raw_ingest_errors,
                                                                                     v_is_raw_ingested)

                    logger.info("{app_name}: Items prepared to insert into log table:{exec_log_dynamodb_items}".format(
                        app_name=app_name, exec_log_dynamodb_items=exec_log_dynamodb_items))

                    if s3_ingestion_status:
                        log_error_code = utility_modules.process_log_insertion(exec_log_dynamodb_items)
                        if log_error_code == 'ValidationException':
                            logger.info("{app_name}: Items insertion into log table failed".format(app_name=app_name))
                            raise ValueError("Items insertion into log table failed")
                        else:
                            insert_flag = True
                            logger.info("{app_name}: Items inserted into log table".format(app_name=app_name))
                else:
                    logger.info(
                        "{app_name}: Input file:{ftp_file_name} already ingested before having last modified date:{v_src_create_date} and current modified date:{v_modified_file_timestamp}".format(
                            app_name=app_name, ftp_file_name=ftp_file_name, v_src_create_date=v_src_create_date,
                            v_modified_file_timestamp=v_modified_file_timestamp))
        #############################################################################
        if v_is_archive == 'Y':
            # Compile regex pattern to match files ending with v_file_pattern
            file_pattern_name = compile(f'{v_file_pattern}')

            # Get list of files in source directory matching the pattern
            source_files = [f for f in ftp_server.nlst(v_citrix_source_location) if file_pattern_name.match(f)]
            print(f"Source files to be archived: {source_files}")

            # Get current date in yyyymmdd format
            current_date = datetime.now().strftime('%Y%m%d')

            # Copy files from source to destination directory with updated names
            for file_name in source_files:
                source_file_path = v_citrix_source_location + file_name
                destination_file_name = f"{current_date}_{file_name}"
                destination_file_path = v_citrix_archive_location + destination_file_name

                # Read file from source directory
                with BytesIO() as file_stream:
                    ftp_server.retrbinary(f"RETR {source_file_path}", file_stream.write)
                    file_stream.seek(0)
                    
                    # Write file to destination directory
                    ftp_server.storbinary(f"STOR {destination_file_path}", file_stream)

                # Delete the source file after copying
                ftp_server.delete(source_file_path)
        ###################################################################################
        ftp_server.quit()

        # Updating is_raw_ingested = 'No' for already non-processed records
        v_process = config_record["raw_pickup_location"]
        v_key_val_pattern = "{}-{}-".format(v_data_source, v_ingestion_subject)
        logger.info("{app_name}: v_key_val_pattern=[{v_key_val_pattern}]".format(app_name=app_name,
                                                                                 v_key_val_pattern=v_key_val_pattern))
        response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)

        if len(records) > 1:
            latest_record = max(records, key=lambda x: x['raw_ingest_start_time'])

            for record in records:
                v_key_val = record["ID-Key"]
                v_raw_ingest_start_time = record["raw_ingest_start_time"]
                v_is_raw_ingested = 'No'
                # keeping one record always empty
                if latest_record["raw_ingest_start_time"] != v_raw_ingest_start_time:
                    update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                                        'is_raw_ingested': v_is_raw_ingested}
                    logger.info("{app_name}: process log update dict:{update_info_dict}".format(app_name=app_name,
                                                                                                update_info_dict=update_info_dict))
                    response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict,
                                                                                                  v_starting_zone)
                    logger.info(
                        "{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(
                            app_name=app_name, response_code=response_code,
                            attribute_changed_value=attribute_changed_value))


    except Exception as e:
        v_error = str(e)
        v_file_size = 0
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name, v_error=v_error))

    ############################################### POST-PROCESS LOGGING ACTIVITY STARTS #######################################################
    if len(v_error) > 500:
        try:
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

    try:
        if insert_flag:
            update_info_dict = {'ID-Key': v_id_key, 'raw_ingest_start_time': start_timestamp,
                                'raw_file_name': v_raw_file_name, 'raw_folder_name': v_raw_folder_name,
                                'is_raw_ingested': v_is_raw_ingested, 'raw_ingest_errors': v_error_short}
            logger.info("{app_name}: process log update dict:{update_info_dict}".format(app_name=app_name,
                                                                                        update_info_dict=update_info_dict))
            response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
            logger.info(
                "{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(
                    app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))
    except Exception as e:
        v_error = v_error_short + " Error from process log update " + str(e)

    if v_error != "":
        utility_modules.message_content(notification_update_items, v_error, v_layer_type, v_env)
        raise RuntimeError(
            "{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,
                                                                                                   v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,
                                                                                        v_config_key=v_config_key))
    ############################################### PROCESS LOGGING ACTIVITY ENDS #######################################################