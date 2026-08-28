import sys
import logging
from datetime import datetime
from awsglue.utils import getResolvedOptions
import utility_modules
import boto3 #Update
s3_client = boto3.client('s3') #Update
logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

def sftp_to_s3_zip_to_unzip(v_config_key):
    ######################################################################################################
    start_timestamp = datetime.today().strftime("%Y-%m-%d-%H:%M:%S")
    v_year, v_month, v_day = datetime.today().strftime("%Y"), datetime.today().strftime("%m"), datetime.today().strftime("%d")

    current_ts = datetime.now()
    current_ts_formatted2 = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    v_process_start_time = current_ts_formatted2
    current_ts_formatted = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    logger.info("current_ts_formatted=", current_ts_formatted)
    ######################################################################################################
    app_name = ''
    v_raw_file_name=''
    output_path= '' #Update
    v_error = ''
    v_error_short = ''
    v_is_raw_ingested = 'No'
    v_raw_folder_name = ''
    v_file_size = 0
    v_layer_type = "RAW"
    v_end_zone = 'na'
    v_id_key = 'NA'
    insert_flag = False
    log_dynamodb_items={}
    filename_wt_exe=''
    exec_log_dynamodb_items={}

    notification_update_items = {'id_key': 'NA', 'glue_ingest_job_id': 'NA', 'glue_ingest_job_run_id': 'NA', 'app_name': 'NA', 'wf_name': 'NA', 'src_file_name': 'NA'}
    try:
        args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
        v_env = args['ENV'].lower().strip()
        logger.info("v_env=", v_env)
        v_config_key = args['config_key']
        notification_update_items['id_key'] = v_config_key
    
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
        notification_update_items['app_name'] = app_name
    
        job_id = args['JOB_NAME']
        notification_update_items['glue_ingest_job_id'] = job_id
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
        v_job_run_id = utility_modules.get_glue_job_run_id(job_id)
        notification_update_items['glue_ingest_job_run_id'] = v_job_run_id
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=v_job_run_id))
    
        v_sftp_source_location = config_record["sftp_source_location"] #Update
        v_data_source = config_record["source"]
        v_ingestion_subject = config_record["ingestion_subject"]
        v_raw_s3_bucket_name = config_record["raw_s3_bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        v_raw_s3_path = config_record["raw_s3_path"]
        v_file_pattern = config_record["file_pattern"]
        v_zone = config_record["processing_zone"]
        v_target_s3_config_path = config_record["target_s3_path"] #Update
        notification_update_items['wf_name'] = config_record["wf_name"].format(ENV=ENV)
        v_secret_name= config_record["secret_name"].format(ENV=ENV)
        v_delete_flag = config_record.get("", "") #update
        v_ftp_flag = config_record.get("is_ftp", "n") #update
        
        
    
        v_starting_zone = v_zone
        if v_starting_zone.lower() == 'raw_start':
            v_end_zone = 'raw_end'
        else:
            v_end_zone = v_zone
    
        # Updating is_raw_ingested = 'No' for already non-processed records
        v_process = config_record["raw_pickup_location"]
        v_key_val_pattern = "{}-{}-".format(v_data_source, v_ingestion_subject)
        logger.info("{app_name}: v_key_val_pattern=[{v_key_val_pattern}]".format(app_name=app_name,v_key_val_pattern=v_key_val_pattern))
        response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)
    
        if len(records) >= 1:
            v_key_val = records[0]["ID-Key"]
            v_raw_ingest_start_time = records[0]["raw_ingest_start_time"]
            v_is_raw_ingested = 'No'
            update_info_dict = {'ID-Key': v_id_key, 'raw_ingest_start_time': v_raw_ingest_start_time, 'is_raw_ingested': v_is_raw_ingested}
            logger.info("{app_name}: process log update dict:{update_info_dict}".format(app_name=app_name, update_info_dict=update_info_dict))
            response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_starting_zone)
            logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(
                    app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))
    
    
        v_target_s3_path = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
        logger.info("{app_name}: Partition value:{v_target_s3_path}".format(app_name=app_name, v_target_s3_path=v_target_s3_path))
    
        v_final_s3_path = "{}{}".format(v_raw_s3_path, v_target_s3_path)
        logger.info("{app_name}: Final S3 output path:{v_final_s3_path}".format(app_name=app_name, v_final_s3_path=v_final_s3_path))
    
        v_raw_folder_name = "s3://{}/{}".format(v_raw_s3_bucket_name, v_final_s3_path)
        logger.info("{app_name}: Raw S3 output folder name:{v_raw_folder_name}".format(app_name=app_name, v_raw_folder_name=v_raw_folder_name))
    
        logger.info("{app_name}: File pattern:{v_file_pattern}".format(app_name=app_name, v_file_pattern=v_file_pattern)) #Update
    
        s3_path_list = [v_raw_s3_bucket_name + "~" + v_raw_s3_path]
        print('s3_path_list: ',s3_path_list) #Update
        s3_valid_flg = utility_modules.s3_path_dtls_valid_n_create(s3_path_list)
        logger.info("{app_name}: bucket existence status:{s3_valid_flg}".format(app_name=app_name, s3_valid_flg=s3_valid_flg))
    
        if not s3_valid_flg:
            error_msg = "S3 bucket name and path not exist,{}-{}".format(v_raw_s3_bucket_name, v_raw_s3_path)
            logger.error("{app_name}: error:{error_msg}".format(app_name=app_name, error_msg=error_msg))
            raise ValueError(error_msg)
        if v_ftp_flag.lower()=='y':
            print("ftp")
            sftp_server = utility_modules.get_ftp_server_conn_secret_name(v_env, v_secret_name) #Update
        
        else:         
            sftp_server = utility_modules.get_sftp_server_conn(v_env, v_secret_name) #Update
        logger.info("{app_name}: sftp server connection:{sftp_server}".format(app_name=app_name, sftp_server=sftp_server))
    
        ################Get all files information fetching from sftp server#######################
        if v_ftp_flag.lower()=='y':
            sftp_file_path = utility_modules.ftp_dlc_files_dtls(sftp_server, v_sftp_source_location, v_file_pattern) #Update

        else:
            sftp_file_path = utility_modules.sftp_dlc_files_dtls(sftp_server, v_sftp_source_location, v_file_pattern) #Update

        logger.info("{app_name}: sftp file path:{sftp_file_path}".format(app_name=app_name, sftp_file_path=sftp_file_path))
    
        if len(sftp_file_path) == 0:
            error_msg = "Sftp file list has fetched Zero records, sftp_file_path={}".format(sftp_file_path) #Update
            logger.error("{app_name}: error:{error_msg}".format(app_name=app_name, error_msg=error_msg))
            raise ValueError(error_msg)
        src_file_names = []
        for key, value in sftp_file_path.items():
            sftp_file_list = value.split(",")
            sftp_folder_location = sftp_file_list[0]
            sftp_file_name = sftp_file_list[1]
            notification_update_items['src_file_name'] = src_file_names.append(sftp_file_name)
            #file_size = sftp_server.size(sftp_folder_location+sftp_file_name)
            print("size of file")
            if v_ftp_flag.lower()=='y':
                file_size = sftp_server.size(sftp_folder_location + sftp_file_name)
            else:
                file_size = sftp_server.stat(sftp_folder_location + sftp_file_name).st_size #Update
            print(file_size)
            v_file_size = str(file_size)+" bytes"
    
            if v_ftp_flag.lower()=='y':
                sftp_server.cwd(sftp_folder_location) #Update
            else:
                sftp_server.chdir(sftp_folder_location) #Update
            if v_ftp_flag.lower()=='y':
                 v_modified_file_timestamp = utility_modules.get_ftp_file_modified_timestamp(sftp_server, sftp_file_name) #Update

            else:
                v_modified_file_timestamp = utility_modules.get_sftp_file_modified_timestamp(sftp_server, sftp_file_name) #Update
            logger.info("{app_name}: modified file timestamp:{v_modified_file_timestamp}".format(app_name=app_name, v_modified_file_timestamp=v_modified_file_timestamp))
    
            ###########using utc time format to fetch the updated files(Delta) in incr #######################
            if v_ftp_flag.lower()=='y':
                sftp_server.cwd(sftp_folder_location)
            else:            
                sftp_server.chdir(sftp_folder_location)
            #print(sftp_server.listdir())
            v_raw_file_name = sftp_file_name
            logger.info("{app_name}: Raw file name:{v_raw_file_name}".format(app_name=app_name, v_raw_file_name=v_raw_file_name))
    
            v_ingested_file_create_dt = utility_modules.get_ingested_file_last_dt_from_process_log_table(sftp_folder_location, sftp_file_name, v_ingestion_subject)
            logger.info("{app_name}: Get last create date from log table:{v_ingested_file_create_dt}".format(app_name=app_name, v_ingested_file_create_dt=v_ingested_file_create_dt))
    
            #current_ts_formatted = str(datetime.utcnow().strftime('%Y%m%d%H%M%S%f'))
            #v_id_key = "{}-{}-{}".format(v_data_source, v_ingestion_subject, current_ts_formatted)
            #logger.info("{app_name}: ID-Key for log record generation:{v_id_key}".format(app_name=app_name, v_id_key=v_id_key))
    
            ################Prepare log information for insert into lfs-lh-dlc-execution-log dynamodb table#######################
        #log_dynamodb_items = {'id_key': v_id_key, 'raw_ingest_start_time': start_timestamp, 'data_source': v_data_source,
        #                      'glue_ingest_job_id': job_id, 'glue_ingest_job_run_id': v_job_run_id,
        #                      'ingestion_subject': v_ingestion_subject, 'raw_file_name': sftp_file_name,
        #                      'bucket_name': v_raw_s3_bucket_name, 'target_s3_path': v_final_s3_path,
        #                      'src_create_date': v_modified_file_timestamp, 'src_file_name': sftp_file_name,
        #                      'src_file_path': sftp_folder_location, 'file_size': v_file_size}
        logger.info("{app_name}: Items prepared to insert into log table:{log_dynamodb_items}".format(app_name=app_name, log_dynamodb_items=log_dynamodb_items))
        # ingestion logic starts
        v_raw_ingest_errors = ''
        filename=''
        v_src_create_date = ''
        for create_dt_items in v_ingested_file_create_dt:
            v_src_create_date = create_dt_items['src_create_date']
            logger.info("{app_name}: Inside loop source create date:{v_src_create_date}".format(app_name=app_name, v_src_create_date=v_src_create_date))
            break
        if not v_src_create_date:
            logger.info("{app_name}: New ZIP file ingestion case".format(app_name=app_name))
            if v_ftp_flag.lower()=='y':
                s3_ingestion_status, v_raw_ingest_errors = utility_modules.s3_write(sftp_server, sftp_file_name, v_raw_s3_bucket_name, v_final_s3_path, v_raw_file_name) #Update
        
            else:
                s3_ingestion_status, v_raw_ingest_errors = utility_modules.write_sftp_to_s3(sftp_server, sftp_file_name, v_raw_s3_bucket_name, v_final_s3_path, v_raw_file_name) #Update
            if not s3_ingestion_status:
                logger.info("{app_name}: New ZIP file ingestion failed".format(app_name=app_name))
                v_is_raw_ingested = 'No'
                raise ValueError(v_raw_ingest_errors)
            else:
                logger.info("{app_name}: New ZIP file ingested successfully".format(app_name=app_name))
                #delete
                print("v_ftp_glag is", v_ftp_flag)
                if v_ftp_flag.lower()!='y':   
                    print("should be deleted")                                   
                    sftp_deltion_status, v_raw_ingest_errors = utility_modules.delete_file_from_sftp(sftp_server, sftp_file_name,v_ftp_flag)
                    if not sftp_deltion_status:
                        logger.info("{app_name}: Deletion from SFTP failed".format(app_name=app_name))
                        raise ValueError(v_raw_ingest_errors)
                    else:
                        sftp_deltion_status, v_raw_ingest_errors = utility_modules.delete_file_from_sftp(sftp_server, sftp_file_name,v_ftp_flag)
                        if not sftp_deltion_status:
                            logger.info("{app_name}: Deletion from SFTP failed".format(app_name=app_name))
                    logger.info("{app_name}: File deleted from SFTP successfully".format(app_name=app_name))
                    
                v_is_raw_ingested = 'No'
                #v_raw_file_name = sftp_file_name.replace(".zip",'')+v_raw_file_name
                zip_file_name = sftp_file_name.replace(".zip",'')
                s3_unzip_status, v_raw_unzip_errors, bucket,output =utility_modules.unzip_zipfile_append_zip_name(v_raw_s3_bucket_name, v_final_s3_path, v_raw_file_name, v_target_s3_config_path,sftp_file_name.replace(".zip",''))   
                if not s3_unzip_status:
                    logger.info("{app_name}: New ZIP file unzip failed".format(app_name=app_name))
                    v_is_raw_ingested = 'No'
                    raise ValueError(v_raw_unzip_errors)
                else:
                    output_path= '/'.join(output.split('/')[:2]) + '/'
                    print(output_path)
                    response = s3_client.list_objects_v2(Bucket=bucket, Prefix=output_path, Delimiter='/')
                    print(response) 
                    for obj in response.get('Contents', []):
                        if obj['Key'].lower().endswith('.txt'):
                            file_key = obj['Key']
                            
                            filename = file_key.split('/')[-1]
                            filename_wt_exe = filename.split('.')[0].lower()
                            destination_folder = output_path + filename.split('.')[0].upper()
                            print("file name destination folder ")  
                            print(filename, destination_folder)
                            copy_source = {
                            'Bucket': bucket,
                            'Key': file_key
                            }
                            destination_key = f"{destination_folder}/{v_target_s3_path}" 
                            destination_key_with_filename = f"{destination_folder}/{v_target_s3_path}{filename}" 
                            s3_client.copy_object(CopySource=copy_source, Bucket=bucket, Key=destination_key_with_filename)
                            s3_client.delete_object(Bucket=bucket, Key=file_key)
                            v_final_target_s3_path=bucket+'/'+destination_key_with_filename
                            v_is_raw_ingested = 'Yes'
                            current_ts_formatted = str(datetime.utcnow().strftime('%Y%m%d%H%M%S%f'))
                            v_id_key = "{}-{}_{}-{}".format(v_data_source, v_ingestion_subject, filename_wt_exe , current_ts_formatted)
                            logger.info("{app_name}: ID-Key for log record generation:{v_id_key}".format(app_name=app_name, v_id_key=v_id_key))
                            log_dynamodb_items = {'id_key': v_id_key, 'raw_ingest_start_time': start_timestamp, 'data_source': v_data_source,
                                 'glue_ingest_job_id': job_id, 'glue_ingest_job_run_id': v_job_run_id,
                                 'ingestion_subject': v_ingestion_subject, 'raw_file_name': filename,
                                'bucket_name': v_raw_s3_bucket_name, 'target_s3_path': destination_key, 'filename':filename, 
                                 'src_create_date': v_modified_file_timestamp, 'src_file_name': sftp_file_name,
                                 'src_file_path': sftp_folder_location, 'file_size': v_file_size}
                            exec_log_dynamodb_items = utility_modules.prepare_log_info_items(log_dynamodb_items, v_raw_ingest_errors, v_is_raw_ingested)
                            logger.info("{app_name}: Items prepared to insert into log table:{exec_log_dynamodb_items}".format(app_name=app_name, exec_log_dynamodb_items=exec_log_dynamodb_items))
                            if s3_ingestion_status & s3_unzip_status:
                                log_error_code = utility_modules.process_log_insertion(exec_log_dynamodb_items)
                                if log_error_code == 'ValidationException':
                                    logger.info("{app_name}: Items insertion into log table failed".format(app_name=app_name))
                                    raise ValueError("Items insertion into log table failed")
                                else:
                                    logger.info("{app_name}: Items inserted into log table".format(app_name=app_name))
                                    v_raw_folder = "s3://{}/{}".format(v_raw_s3_bucket_name, destination_key)
                                    update_info_dict = {'ID-Key': v_id_key, 'raw_ingest_start_time': start_timestamp, 'raw_file_name': filename, 'raw_folder_name': v_raw_folder, 'is_raw_ingested': v_is_raw_ingested, 'raw_ingest_errors': v_error_short}
                                    logger.info("{app_name}: process log update dict:{update_info_dict}".format(app_name=app_name, update_info_dict=update_info_dict))
                                    response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
                                    logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))
        else:
            v_last_modi_timestamp = datetime.strptime(v_src_create_date, '%Y-%m-%d %H:%M:%S')
            v_file_timestamp = datetime.strptime(v_modified_file_timestamp, '%Y-%m-%d %H:%M:%S')
            if v_file_timestamp > v_last_modi_timestamp:
                logger.info("{app_name}: Modified file ingestion case".format(app_name=app_name))
                if v_ftp_flag.lower()=='y':
                    s3_ingestion_status, v_raw_ingest_errors = utility_modules.s3_write(sftp_server, sftp_file_name, v_raw_s3_bucket_name, v_final_s3_path, v_raw_file_name) #Update

                else:
                    s3_ingestion_status, v_raw_ingest_errors = utility_modules.write_sftp_to_s3(sftp_server, sftp_file_name, v_raw_s3_bucket_name, v_final_s3_path, v_raw_file_name) #Update
                #s3_unzip_status, v_raw_unzip_errors, bucket,output =utility_modules.unzip_zipfile_append_zip_name(v_raw_s3_bucket_name, v_final_s3_path, v_raw_file_name, v_target_s3_config_path)   
                s3_unzip_status, v_raw_unzip_errors, bucket,output =utility_modules.unzip_zipfile_append_zip_name(v_raw_s3_bucket_name, v_final_s3_path, v_raw_file_name, v_target_s3_config_path,sftp_file_name.replace(".zip",''))   

                print(output)
                if not s3_ingestion_status & s3_unzip_status:
                    logger.info("{app_name}: Modified file ingestion failed".format(app_name=app_name))
                    v_is_raw_ingested = 'No'
                    raise ValueError(v_raw_ingest_errors)
                else:
                    '''
                    output_path= '/'.join(output.split('/')[:2]) + '/'
                    print(output_path)
                    response = s3_client.list_objects_v2(Bucket=bucket, Prefix=output_path, Delimiter='/')
                    print(response) 
                    for obj in response.get('Contents', []):
                        if obj['Key'].endswith('.txt'):
                            file_key = obj['Key']
                            print(file_key)
                            filename = file_key.split('/')[-1]
                            filename_wt_exe = filename.split('.')[0].lower()
                            destination_folder = output_path + filename.split('.')[0].upper()  
                            print(filename, destination_folder)
                            copy_source = {
                                'Bucket': bucket,
                                'Key': file_key
                            }
                            destination_key = f"{destination_folder}/{v_target_s3_path}" 
                            destination_key_with_filename = f"{destination_folder}/{v_target_s3_path}{filename}" 
                            s3_client.copy_object(CopySource=copy_source, Bucket=bucket, Key=destination_key_with_filename)
                            s3_client.delete_object(Bucket=bucket, Key=file_key)
                            '''           
                    logger.info("{app_name}: Modified file ingested successfully".format(app_name=app_name))
                    #v_is_raw_ingested = 'Yes'
                    print("v_ftp_glag is", v_ftp_flag)
                    if v_ftp_flag.lower()!='y':   
                        print("should be deleted")                                   
                        sftp_deltion_status, v_raw_ingest_errors = utility_modules.delete_file_from_sftp(sftp_server, sftp_file_name,v_ftp_flag)
                        if not sftp_deltion_status:
                            logger.info("{app_name}: Deletion from SFTP failed".format(app_name=app_name))
                            raise ValueError(v_raw_ingest_errors)
                        else:
                            sftp_deltion_status, v_raw_ingest_errors = utility_modules.delete_file_from_sftp(sftp_server, sftp_file_name,v_ftp_flag)
                            if not sftp_deltion_status:
                                logger.info("{app_name}: Deletion from SFTP failed".format(app_name=app_name))
                        logger.info("{app_name}: File deleted from SFTP successfully".format(app_name=app_name))
                                
                    v_is_raw_ingested = 'No'
                    zip_file_name = sftp_file_name.replace(".zip",'')
                    s3_unzip_status, v_raw_unzip_errors, bucket,output =utility_modules.unzip_zipfile_append_zip_name(v_raw_s3_bucket_name, v_final_s3_path, v_raw_file_name, v_target_s3_config_path,sftp_file_name.replace(".zip",''))   
                    if not s3_unzip_status:
                        logger.info("{app_name}: Modified file unzip failed".format(app_name=app_name))
                        v_is_raw_ingested = 'No'
                        raise ValueError(v_raw_unzip_errors)
                    else:
                        output_path= '/'.join(output.split('/')[:2]) + '/'
                        print(output_path)
                        response = s3_client.list_objects_v2(Bucket=bucket, Prefix=output_path, Delimiter='/')
                        print(response) 
                        for obj in response.get('Contents', []):
                            if obj['Key'].lower().endswith('.txt'):
                                file_key = obj['Key']
                                
                                filename = file_key.split('/')[-1]
                                filename_wt_exe = filename.split('.')[0].lower()
                                destination_folder = output_path + filename.split('.')[0].upper()
                                print("file name destination folder ")  
                                print(filename, destination_folder)
                                copy_source = {
                                'Bucket': bucket,
                                'Key': file_key
                                }
                                destination_key = f"{destination_folder}/{v_target_s3_path}" 
                                destination_key_with_filename = f"{destination_folder}/{v_target_s3_path}{filename}" 
                                s3_client.copy_object(CopySource=copy_source, Bucket=bucket, Key=destination_key_with_filename)
                                s3_client.delete_object(Bucket=bucket, Key=file_key)
                                v_final_target_s3_path=bucket+'/'+destination_key_with_filename
                                v_is_raw_ingested = 'Yes'
                                current_ts_formatted = str(datetime.utcnow().strftime('%Y%m%d%H%M%S%f'))
                                v_id_key = "{}-{}_{}-{}".format(v_data_source, v_ingestion_subject, filename_wt_exe, current_ts_formatted)
                                logger.info("{app_name}: ID-Key for log record generation:{v_id_key}".format(app_name=app_name, v_id_key=v_id_key))
                                log_dynamodb_items = {'id_key': v_id_key, 'raw_ingest_start_time': start_timestamp, 'data_source': v_data_source,
                                 'glue_ingest_job_id': job_id, 'glue_ingest_job_run_id': v_job_run_id,
                                 'ingestion_subject': v_ingestion_subject, 'raw_file_name': sftp_file_name,
                                'bucket_name': v_raw_s3_bucket_name, 'target_s3_path': destination_key, 'filename':filename, 
                                 'src_create_date': v_modified_file_timestamp, 'src_file_name': sftp_file_name,
                                 'src_file_path': sftp_folder_location, 'file_size': v_file_size}
                                print(log_dynamodb_items)
                                #exec_log_dynamodb_items, v_raw_folder_name = utility_modules.prepare_log_info_items(log_dynamodb_items, v_raw_ingest_errors, v_is_raw_ingested)
                                exec_log_dynamodb_items = utility_modules.prepare_log_info_items(log_dynamodb_items, v_raw_ingest_errors, v_is_raw_ingested)

                                logger.info("{app_name}: Items prepared to insert into log table:{exec_log_dynamodb_items}".format(app_name=app_name, exec_log_dynamodb_items=exec_log_dynamodb_items))
                                if s3_ingestion_status & s3_unzip_status:
                                    log_error_code = utility_modules.process_log_insertion(exec_log_dynamodb_items)
                                    if log_error_code == 'ValidationException':
                                        logger.info("{app_name}: Items insertion into log table failed".format(app_name=app_name))
                                        raise ValueError("Items insertion into log table failed")
                                    else:
                                        logger.info("{app_name}: Items inserted into log table".format(app_name=app_name))
                                        v_raw_folder = "s3://{}/{}".format(v_raw_s3_bucket_name, destination_key)
                                        update_info_dict = {'ID-Key': v_id_key, 'raw_ingest_start_time': start_timestamp, 'raw_file_name': filename, 'raw_folder_name': v_raw_folder, 'is_raw_ingested': v_is_raw_ingested, 'raw_ingest_errors': v_error_short}
                                        logger.info("{app_name}: process log update dict:{update_info_dict}".format(app_name=app_name, update_info_dict=update_info_dict))
                                        response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
                                        logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))
            else:
                logger.info("{app_name}: Input file:{sftp_file_name} already ingested before having last modified date:{v_src_create_date} and current modified date:{v_modified_file_timestamp}".format(app_name=app_name, sftp_file_name=sftp_file_name, v_src_create_date=v_src_create_date, v_modified_file_timestamp=v_modified_file_timestamp))
    
        sftp_server.close()
    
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
    
    #try:
        #if insert_flag: #bring in loop 
            #update_info_dict = {'ID-Key': v_id_key, 'raw_ingest_start_time': start_timestamp, 'raw_folder_name': v_raw_folder_name, 'is_raw_ingested': v_is_raw_ingested, 'raw_ingest_errors': v_error_short}
            #logger.info("{app_name}: process log update dict:{update_info_dict}".format(app_name=app_name, update_info_dict=update_info_dict))
            #response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
            #logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))
    #except Exception as e:
        #v_error = v_error_short + " Error from process log update " + str(e)
    
    if v_error != "":
        #utility_modules.message_content(notification_update_items, v_error, v_layer_type, v_env)
        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name, v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name, v_config_key=v_config_key))
    ############################################### PROCESS LOGGING ACTIVITY ENDS #######################################################