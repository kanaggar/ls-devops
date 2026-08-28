import sys
import datetime
from datetime import datetime
from dateutil import parser
from awsglue.utils import getResolvedOptions
import lfs_gj_ctx_file_util
import sftp_citrix_common
import pandas as pd
import boto3

args = getResolvedOptions(sys.argv, ['ENV'])
v_env=args['ENV'].lower().strip()
print("v_env=",v_env)

############################################### PROCESS LOGGING ACTIVITY STARTS #######################################################
start_timestamp = datetime.today().strftime("%Y-%m-%d-%H:%M:%S")
v_year, v_month, v_day = datetime.today().strftime("%Y"), datetime.today().strftime("%m"), datetime.today().strftime("%d")
parameters = getResolvedOptions(sys.argv, ['job_name','s3_bucket_name','s3_path','config_table_name','log_table_name','config_key_prefix'])
v_glue_ingest_job_id = parameters['job_name']
v_bucket_name = parameters['s3_bucket_name']
v_s3_path = parameters['s3_path']
v_target_s3_path = "{}year={}/month={}/day={}/".format(v_s3_path,v_year,v_month,v_day)
v_config_table_name = parameters['config_table_name']
v_log_table_name = parameters['log_table_name']
v_config_key_prefix = parameters['config_key_prefix']
v_job_id = lfs_gj_ctx_file_util.get_glue_job_run_id(v_glue_ingest_job_id)
v_filename,v_source_location,v_source,v_file_name_prefix,v_injestion_subject='','','','',''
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
    file_name_arr = v_filename.split(" ")
    v_file_name_prefix = str(file_name_arr[0])
    v_injestion_subject = str(get_item['injestion_subject'])

################Get all files information fetching from sftp server#######################
sftp_file_path = lfs_gj_ctx_file_util.sftp_files_dtls(ftp_client, v_source_location, v_filename, v_file_name_prefix)
if len(sftp_file_path) == 0:
    error_msg = "Citrix sftp file list has Either fetched Zero  or More than one records,sftp_file_path={}".format(sftp_file_path)
    lfs_gj_ctx_file_util.message_content(error_msg,v_layer_type)
    raise ValueError(error_msg)

for key, value in sftp_file_path.items():
    sftp_file_list = value.split(",")
    #print("File Name:::::", str(sftp_file_list[1]))
    if str(sftp_file_list[1]) == "MAP_BreakdownReport $ 202302.xlsx":
        print("File Name:::::", str(sftp_file_list[1]))
        file_size = ftp_client.size(sftp_file_list[0]+sftp_file_list[1])
        v_file_size = str(file_size)+" bytes"
        ftp_client.cwd(sftp_file_list[0])
        v_utc_time = lfs_gj_ctx_file_util.get_sftp_file_timestamp(ftp_client, sftp_file_list[1])
        current_ts_formatted = str(datetime.utcnow().strftime('%Y%m%d%H%M%S%f'))
        v_id_key = "{}-{}-{}".format(v_source,v_filename,current_ts_formatted)
        ftp_client.cwd(sftp_file_list[0])
        v_logdatetime = str(datetime.today().strftime("%Y-%m-%d-%H:%M:%S"))
        file_name_arr = str(sftp_file_list[1]).split('.')
        v_raw_file_name = "{}_{}.{}".format(file_name_arr[0],v_logdatetime,file_name_arr[1])
        v_get_sftp_file_dt = lfs_gj_ctx_file_util.get_sftp_file_last_dt(v_log_table_name, sftp_file_list[1], sftp_file_list[0])
        v_src_create_date =''
        v_raw_ingest_errors = ''
        for sftp_items in v_get_sftp_file_dt:
            v_src_create_date = sftp_items['src_create_date']
            ################Prepare log information for insert into lfs-lh-gtn-execution-log dynamodb table#######################
            exec_log_dynamodb_items = {'id_key': v_id_key,'raw_ingest_start_time': start_timestamp,'data_source': v_source,'glue_ingest_job_id': v_glue_ingest_job_id,'glue_ingest_job_run_id': v_job_id,'ingestion_subject': v_injestion_subject,'is_raw_ingested': 'Yes','raw_file_name': v_raw_file_name,'bucket_name': v_bucket_name, 'target_s3_path': v_target_s3_path,'raw_ingest_errors': v_raw_ingest_errors,'src_create_date': v_utc_time,'src_file_name': sftp_file_list[1], 'src_file_path': sftp_file_list[0],'file_size': v_file_size}
            v_bucket_name = "lfs-lh-dev-pro-us-east-1-711121657991_test1111111"
            #s3_ingestion_status,v_raw_ingest_errors = lfs_gj_ctx_file_util.s3_write(ftp_client, sftp_file_list[1], v_bucket_name, v_target_s3_path, v_raw_file_name)
            #print("{}-{}".format(s3_ingestion_status,v_raw_ingest_errors))
            log_error_code,log_error_msg = lfs_gj_ctx_file_util.insert_log_items_dynamo(v_log_table_name, exec_log_dynamodb_items)
            if log_error_code == 'ValidationException':
                lfs_gj_ctx_file_util.message_content(log_error_code,log_error_msg)
                
            print("log_error_code:{}===log_error_msg:{}".format(log_error_code, log_error_msg))
            #if s3_ingestion_status == False:
                #lfs_gj_ctx_file_util.message_content(v_raw_ingest_errors,v_layer_type)
                
            if not v_src_create_date:
                print("")
                #lfs_gj_ctx_file_util.s3_write(ftp_client, sftp_file_list[1], v_bucket_name, v_target_s3_path, v_raw_file_name)
                #lfs_gj_ctx_file_util.insert_log_items_dynamo(v_log_table_name, insert_exec_log_items)
            else:
                v_last_modi_timestamp = datetime.strptime(v_src_create_date, '%Y-%m-%d %H:%M:%S')
                v_file_timestamp = datetime.strptime(v_utc_time, '%Y-%m-%d %H:%M:%S')
                if v_file_timestamp > v_last_modi_timestamp:
                    #lfs_gj_ctx_file_util.s3_write(ftp_client, sftp_file_list[1], v_bucket_name, v_target_s3_path, v_raw_file_name)
                    #lfs_gj_ctx_file_util.insert_log_items_dynamo(v_log_table_name, insert_exec_log_items)
                    print("")
            #lfs_gj_ctx_file_util.insert_log_items_dynamo(v_log_table_name, insert_exec_log_items)
        
ftp_client.quit()
############################################### PROCESS LOGGING ACTIVITY ENDS #######################################################