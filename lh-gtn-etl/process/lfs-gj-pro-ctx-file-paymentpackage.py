import sys
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
import sys
import boto3
import pandas as pd
import openpyxl
from io import BytesIO
import io
import datetime
from datetime import datetime
from dateutil import parser
import lfs_gj_ctx_file_util
import sftp_citrix_common

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','src_pipeline_config_table','log_table','id_key_prefix','job_name','process_bucket_name','config_key_id','process_bkt_key'])

v_env=args['ENV'].lower().strip()
print("v_env=",v_env)

sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)
logger = glueContext.get_logger()
job.init(args['JOB_NAME'], args)
############################################### PROCESS LOGGING ACTIVITY STARTS #######################################################
start_timestamp = str(datetime.today().strftime("%Y-%m-%d-%H:%M:%S"))
v_year, v_month, v_day = datetime.today().strftime("%Y"), datetime.today().strftime("%m"), datetime.today().strftime("%d")
v_src_pipeline_config_table = args['src_pipeline_config_table']
v_log_table = args['log_table']
v_id_key_prefix = args['id_key_prefix']
v_glue_ingest_job_id = args['job_name']
v_job_id = lfs_gj_ctx_file_util.get_glue_job_run_id(v_glue_ingest_job_id)
v_s3_process_bkt_name = args['process_bucket_name']
process_bkt_key = args['process_bkt_key']
v_process_bkt_key = "{}year={}/month={}/day={}/".format(process_bkt_key,v_year,v_month,v_day)
v_config_key_id = args['config_key_id']
config_key_id_arr = v_config_key_id.split(',')
v_layer_type = "PROCESS"
v_validation_type = "PRE-VALID"
validation_dict = {'glue_process_job_run_id': v_job_id,'glue_process_job_id': v_glue_ingest_job_id}
dynamo_tbl_list = [v_src_pipeline_config_table, v_log_table]
dynamo_tbl_flg,error_msg,table_name = lfs_gj_ctx_file_util.dynamo_db_table_valid(dynamo_tbl_list)
if dynamo_tbl_flg == False:
    lfs_gj_ctx_file_util.message_content(validation_dict,error_msg,v_validation_type,v_env)
    raise ValueError("Dynamo DB Table: {} not exist".format(table_name))
    
s3_path_list = [v_s3_process_bkt_name+"~"+process_bkt_key]
s3_valid_flg = lfs_gj_ctx_file_util.s3_path_dtls_valid(s3_path_list)

if s3_valid_flg == False:
    error_msg = "S3 bucket name and path not exist,{}-{}".format(v_s3_process_bkt_name,process_bkt_key)
    lfs_gj_ctx_file_util.message_content(validation_dict,error_msg,v_validation_type,v_env)
    raise ValueError(error_msg)
################Get config information from lfs-lh-gtn-src-data-pipeline-config dyanamodb#######################
print("{}-{}".format(v_src_pipeline_config_table,v_id_key_prefix))
config_tbl_response,response_code = lfs_gj_ctx_file_util.get_cetrix_config_items_dynamo(v_src_pipeline_config_table, v_id_key_prefix)
if len(config_tbl_response) == 0 or response_code != 200:
    error_msg = "scan_dynamo_config_by_key has fetched Zero configurations and should have one or more records,config_records={}".format(config_tbl_response)
    lfs_gj_ctx_file_util.message_content(validation_dict,error_msg,v_validation_type,v_env)
    raise ValueError(error_msg)
    
print("{}-{}-{}-{}".format(config_key_id_arr[0],config_key_id_arr[1],config_key_id_arr[2],config_key_id_arr[3]))
source,ingestion_subject='',''
for config in config_tbl_response:
    v_id_key = str(config['ID-Key'])
    print("id_key:::{}".format(v_id_key))
    source = str(config['source'])
    ingestion_subject = str(config['ingestion_subject'])

################Get process ingestion information from lfs-lh-gtn-execution-log dynamodb table#######################
print("{}-{}".format(v_log_table,source))
log_tbl_response = lfs_gj_ctx_file_util.get_process_ingest_file_list(v_log_table, source, ingestion_subject)
print("log_tbl_response====>",str(len(log_tbl_response)))
if len(log_tbl_response) == 0:
    error_msg = "Citrix log raw list has Either fetched Zero  or More than one records,sftp_file_path={}".format(log_tbl_response)
    lfs_gj_ctx_file_util.message_content(validation_dict,error_msg,v_validation_type,v_env)
    raise ValueError(error_msg)
#header_list = ['src_file_name', 'src_file_path', 'raw_file_name', 'raw_file_folder_Name']
#sftp_unmatched_csv_df = pd.DataFrame(columns=header_list)
cnt = 0
incons_files = []
for log_items in log_tbl_response:
    raw_file_folder_Name = log_items['raw_folder_Name']
    raw_file_name = log_items['raw_file_name']
    src_file_name = log_items['src_file_name']
    src_file_name = src_file_name.replace(' ', '_')
    src_file_path = log_items['src_file_path']
    id_key = log_items['ID-Key']
    raw_ingest_start_time = log_items['raw_ingest_start_time']
    input_path = "s3://{}{}".format(raw_file_folder_Name, raw_file_name)
    raw_folder_Name_arr = raw_file_folder_Name.split('/',1)
    raw_bkt_name = str(raw_folder_Name_arr[0])
    raw_file_path = "{}{}".format(str(raw_folder_Name_arr[1]),raw_file_name)
    print("raw_bkt_name:{}-raw_file_path:{}".format(raw_bkt_name,raw_file_path))
    s3_path_flg,s3_path_error=lfs_gj_ctx_file_util.s3_path_check(raw_bkt_name,raw_file_path)
    print("s3_path_flg:{}-s3_path_error:{}".format(s3_path_flg,s3_path_error))
    if s3_path_flg == True:
        #excel_data_df = pd.read_excel(read_excel_data, sheet_name,index_col=[0])
        raw_xl_df = pd.read_excel(input_path, sheet_name='FFS medicaid Details')
        raw_xl_final_df = raw_xl_df.iloc[:, 0:7]
        #print(raw_xl_final_df)
        
        #### as per discussion with Sri, we need handle this better in a dynamic way or else it would fail or data will be wrong###
        concat_df = pd.DataFrame(columns=['ProductType', '3Q21', '4Q21', '1Q22', '2Q22', '3Q22', '4Q22', 'State', 'Create_Date'])
        cnt = 0
        flag = 'N'
        state_flg = 'N'
        state = 'IL'
        logdate = datetime.today().strftime("%Y-%m-%d-%H:%M:%S")
        for index, row in raw_xl_final_df.iterrows():
            if row['IL'] == 'Total Rebate' or row['IL'] == 'Total Units':
                flag = 'N'
                state_flg = 'N'
            if state_flg == 'N' and row['IL'] != 'Paid Units':
                state = row['IL']
            #print("1-{}-{}-{}-{}".format(row['IL'], row['Unnamed: 1'], row['Unnamed: 2'], row['Unnamed: 3']))
            if row['IL'] == 'Paid Units' or flag == 'Y':
                concat_df.loc[cnt] = [row['IL'], row['Unnamed: 1'], row['Unnamed: 2'], row['Unnamed: 3'],row['Unnamed: 4'], row['Unnamed: 5'], row['Unnamed: 6'], state, logdate]
                cnt += 1
                flag = 'Y'
                state_flg = 'Y'
        raw_output_df = concat_df.fillna(0)
        final_raw_output_df = raw_output_df[raw_output_df['ProductType'] != 'Paid Units']
        #print(raw_output_df)
        final_output_df = pd.melt(final_raw_output_df, id_vars=["State", "ProductType", "Create_Date"], var_name="Qtr", value_name="Rebate")
        csv_file_arry = src_file_name.split(".")
        logdatetime = str(datetime.today().strftime("%Y-%m-%d-%H:%M:%S"))
        csv_path = str(v_process_bkt_key)+str(csv_file_arry[0])+"_"+logdatetime+".csv"
        process_file_name = str(csv_file_arry[0])+"_"+logdatetime+".csv"
        process_folder_name = str(v_s3_process_bkt_name)+"/"+str(v_process_bkt_key)
        is_process_ingested = 'No'
        s3_ingestion_status,v_raw_ingest_errors = lfs_gj_ctx_file_util.save_as_without_index_csv(final_output_df, v_s3_process_bkt_name, csv_path)
        process_update_items = {'id_key': id_key,'glue_process_job_id': v_glue_ingest_job_id,'glue_process_job_run_id': v_job_id,'process_file_name': process_file_name,'process_folder_name': process_folder_name,'process_start_time': start_timestamp,'table_name': v_log_table,'src_file_name': src_file_name, 'expected_schema': '','src_schema': ''}
        is_process_ingested = 'Yes'
        if s3_ingestion_status == False:
            is_process_ingested = 'No'
            lfs_gj_ctx_file_util.message_content(process_update_items,v_raw_ingest_errors,v_layer_type,v_env)
        process_error = v_raw_ingest_errors
        log_error_code,log_error_msg = lfs_gj_ctx_file_util.update_process_log_items(v_log_table, id_key, raw_ingest_start_time, process_update_items, 'PASS', process_error, is_process_ingested)
        if log_error_code == 'ValidationException':
            lfs_gj_ctx_file_util.message_content(process_update_items,log_error_msg,v_layer_type,v_env)
    else:
        lfs_gj_ctx_file_util.message_content(validation_dict,s3_path_error,v_validation_type,v_env)
############################################### PROCESS LOGGING ACTIVITY END #######################################################
job.commit()