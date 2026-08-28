import sys
import datetime
from datetime import datetime
from dateutil import parser
from awsglue.utils import getResolvedOptions
import lfs_gj_ctx_file_util
import sftp_citrix_common
import pandas as pd
import boto3

############################################### PROCESS LOGGING ACTIVITY STARTS #######################################################
start_timestamp = datetime.today().strftime("%Y-%m-%d-%H:%M:%S")
v_year, v_month, v_day = datetime.today().strftime("%Y"), datetime.today().strftime("%m"), datetime.today().strftime("%d")
parameters = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','s3_bucket_name','s3_path','config_table_name','log_table_name','config_key_prefix'])

v_env=parameters['ENV'].lower().strip()
print("v_env=",v_env)

v_glue_ingest_job_id = parameters['JOB_NAME']
v_bucket_name = parameters['s3_bucket_name']
v_s3_path = parameters['s3_path']
                                    
v_target_s3_path = "{}year={}/month={}/day={}/".format(v_s3_path,v_year,v_month,v_day)
v_config_table_name = parameters['config_table_name']
v_log_table_name = parameters['log_table_name']
v_config_key_prefix = parameters['config_key_prefix']
v_job_id = lfs_gj_ctx_file_util.get_glue_job_run_id(v_glue_ingest_job_id)
v_filename,v_source_location,v_source,v_file_name_pattern,v_ingestion_subject='','','','',''
v_layer_type = "RAW"


dynamo_tbl_list = [v_config_table_name, v_log_table_name]
dynamo_tbl_flg,error_msg,table_name = lfs_gj_ctx_file_util.dynamo_db_table_valid(dynamo_tbl_list)
if dynamo_tbl_flg == False:
    lfs_gj_ctx_file_util.message_content(error_msg,v_layer_type)
    raise ValueError("Dynamo DB Table: {} not exist".format(table_name))

s3_path_list = [v_bucket_name+"~"+v_s3_path]
s3_valid_flg = lfs_gj_ctx_file_util.s3_path_dtls_valid_n_create(s3_path_list)

if s3_valid_flg == False:
    error_msg = "S3 bucket name and path not exist,{}-{}".format(v_bucket_name,v_s3_path)
    lfs_gj_ctx_file_util.message_content(error_msg,v_layer_type)
    raise ValueError(error_msg)
ftp_client = lfs_gj_ctx_file_util.get_sftp_client_conn(v_env)
cetrix_config_items_resp,response_code = lfs_gj_ctx_file_util.get_cetrix_config_items_dynamo(v_config_table_name, v_config_key_prefix)
                               
print("cetrix_config_items_resp length:{},response_code:{}".format(len(cetrix_config_items_resp),response_code))
if len(cetrix_config_items_resp) == 0 or response_code != 200:
    error_msg = "scan_dynamo_config_by_key has fetched Zero configurations and should have one or more records,config_records={}".format(cetrix_config_items_resp)
    lfs_gj_ctx_file_util.message_content(error_msg,v_layer_type)
    raise ValueError(error_msg)

################Get config information from lfs-lh-gtn-src-data-pipeline-config dyanamodb table#######################
for get_item in cetrix_config_items_resp:
    v_filename = str(get_item['filename'])
    v_source_location = str(get_item['source_location'])+"/"
    v_source = str(get_item['source'])
    v_file_name_pattern = get_item['file_name_pattern']
    v_scan_from_year = int(get_item['scan_from_year'])
    v_ingestion_subject = str(get_item['ingestion_subject'])
    v_file_pattern_to_exclude = str(get_item['file_pattern_to_exclude'])

################Get all files information fetching from sftp server#######################
sftp_file_path_dict = lfs_gj_ctx_file_util.sftp_files_dtls_payment_package(ftp_client, v_source_location, v_filename, v_file_name_pattern,v_file_pattern_to_exclude,v_scan_from_year)
if len(sftp_file_path_dict) == 0:
    error_msg = "Citrix sftp file list has Either fetched Zero  or More than one records,sftp_file_path_dict={}".format(sftp_file_path_dict)
    lfs_gj_ctx_file_util.message_content(error_msg,v_layer_type)
    raise ValueError(error_msg)

########################################Raw ingestion execution Start###########################################################
for value in sftp_file_path_dict.values():
    sftp_file_list = value.split(",")
    file_size = ftp_client.size(sftp_file_list[0]+sftp_file_list[1])
    v_file_size = str(file_size)+" bytes"
    ftp_client.cwd(sftp_file_list[0])
    v_utc_time = lfs_gj_ctx_file_util.get_sftp_file_timestamp(ftp_client, sftp_file_list[1])
    current_ts_formatted = str(datetime.utcnow().strftime('%Y%m%d%H%M%S%f'))
    v_id_key = "{}-{}-{}".format(v_source,v_ingestion_subject,current_ts_formatted)
    ftp_client.cwd(sftp_file_list[0])
    v_logdatetime = str(datetime.today().strftime("%Y-%m-%d-%H:%M:%S"))
    file_name_arr = str(sftp_file_list[1]).split('.')
    v_raw_file_name = "{}_{}.{}".format(file_name_arr[0],v_logdatetime,file_name_arr[1])
    print("v_log_table_name:{}-sftp_file_list[1]:{}-sftp_file_list[0]:{}-v_ingestion_subject:{}".format(v_log_table_name, sftp_file_list[1], sftp_file_list[0], v_ingestion_subject))
    v_get_sftp_file_dt = lfs_gj_ctx_file_util.get_sftp_file_last_dt(v_log_table_name, sftp_file_list[1], sftp_file_list[0], v_ingestion_subject)
    print("v_get_sftp_file_dt:{}".format(v_get_sftp_file_dt))
    v_src_create_date =''
    v_raw_ingest_errors = ''
    is_raw_ingested = 'No'
    src_create_date_list = []
    for sftp_items in v_get_sftp_file_dt:
        src_create_date_list.append(sftp_items['src_create_date'])
    print("====>",src_create_date_list)
    if len(src_create_date_list):
        print(src_create_date_list)
        date_sort_list = lfs_gj_ctx_file_util.sort_dates(src_create_date_list)
        v_src_create_date = str(date_sort_list[len(date_sort_list)-1])
    print("v_src_create_date====>{}".format(v_src_create_date))    
    ################Prepare log information for insert into lfs-lh-gtn-execution-log dynamodb table#######################
    log_dynamodb_items = {'id_key': v_id_key,'raw_ingest_start_time': start_timestamp,'data_source': v_source,'glue_ingest_job_id': v_glue_ingest_job_id,'glue_ingest_job_run_id': v_job_id,'ingestion_subject': v_ingestion_subject,'raw_file_name': v_raw_file_name,'bucket_name': v_bucket_name, 'target_s3_path': v_target_s3_path,'src_create_date': v_utc_time,'src_file_name': sftp_file_list[1], 'src_file_path': sftp_file_list[0],'file_size': v_file_size,'table_name': v_log_table_name}
    #v_bucket_name = "lfs-lh-dev-raw-us-east-1-711121657991-Test"
    if not v_src_create_date:
        ################S3 write when source create date is blank#######################
        print("S3 write when source create date is blank")
        s3_ingestion_status,v_raw_ingest_errors = lfs_gj_ctx_file_util.s3_write(ftp_client, sftp_file_list[1], v_bucket_name, v_target_s3_path, v_raw_file_name)
        is_raw_ingested = 'Yes'
        if s3_ingestion_status == False:
            is_raw_ingested = 'No'
            lfs_gj_ctx_file_util.message_content(log_dynamodb_items,v_raw_ingest_errors,v_layer_type,v_env)
        exec_log_dynamodb_items = lfs_gj_ctx_file_util.prepare_log_info_items(log_dynamodb_items,v_raw_ingest_errors,is_raw_ingested)
        log_error_code,log_error_msg = lfs_gj_ctx_file_util.insert_log_items_dynamo(v_log_table_name, exec_log_dynamodb_items)
        if log_error_code == 'ValidationException':
            lfs_gj_ctx_file_util.message_content(log_dynamodb_items,log_error_code,v_layer_type,v_env)
    else:
        v_last_modi_timestamp = datetime.strptime(v_src_create_date, '%Y-%m-%d %H:%M:%S')
        v_file_timestamp = datetime.strptime(v_utc_time, '%Y-%m-%d %H:%M:%S')
        ################S3 write when source create date > last run time #######################
        print("File_name:{}-v_file_timestamp:{}-v_last_modi_timestamp:{}".format(str(sftp_file_list[1]),v_file_timestamp,v_last_modi_timestamp))
        if v_file_timestamp > v_last_modi_timestamp:
            print("S3 write when source create date gt last run time")
            print("v_bucket_name:{}-v_file_timestamp:{}-v_last_modi_timestamp:{}".format(v_bucket_name,v_file_timestamp,v_last_modi_timestamp))
            s3_ingestion_status,v_raw_ingest_errors = lfs_gj_ctx_file_util.s3_write(ftp_client, sftp_file_list[1], v_bucket_name, v_target_s3_path, v_raw_file_name)
            is_raw_ingested = 'Yes'
            if s3_ingestion_status == False:
                is_raw_ingested = 'No'
                lfs_gj_ctx_file_util.message_content(log_dynamodb_items,v_raw_ingest_errors,v_layer_type,v_env)
            exec_log_dynamodb_items = lfs_gj_ctx_file_util.prepare_log_info_items(log_dynamodb_items,v_raw_ingest_errors,is_raw_ingested)
            if s3_ingestion_status == True:
                log_error_code,log_error_msg = lfs_gj_ctx_file_util.insert_log_items_dynamo(v_log_table_name, exec_log_dynamodb_items)
                if log_error_code == 'ValidationException':
                    lfs_gj_ctx_file_util.message_content(log_dynamodb_items,log_error_msg,v_layer_type,v_env)
############################################### LOGGING PROCESS INTO DYNAMO DB ACTIVITY ENDS ##################################################
ftp_client.quit()
########################################Raw ingestion execution End###########################################################