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
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','src_pipeline_config_table','log_table','id_key_prefix','job_name','process_bucket_name','config_key_id','process_bkt_key','mandatory_columns'])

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

try:
    v_mandatory_columns = args['mandatory_columns']
except Exception:
    v_mandatory_columns="Adjudication Key,NPI,Rx ID,NDC,Product Description,Date Filled,Quantity,Rebate Per Quantity,Rebate,Payment Date,Payment Number"

v_mandatory_columns_list=v_mandatory_columns.split(",")


v_layer_type = "PROCESS"
v_validation_type = "PRE-VALID"
validation_dict = {'glue_process_job_run_id': v_job_id,'glue_process_job_id': v_glue_ingest_job_id}
dynamo_tbl_list = [v_src_pipeline_config_table, v_log_table]
dynamo_tbl_flg,error_msg,table_name = lfs_gj_ctx_file_util.dynamo_db_table_valid(dynamo_tbl_list)
if dynamo_tbl_flg == False:
    lfs_gj_ctx_file_util.message_content(validation_dict,error_msg,v_validation_type,v_env)
    raise ValueError("Dynamo DB Table: {} not exist".format(table_name))
    
s3_path_list = [v_s3_process_bkt_name+"~"+process_bkt_key]
s3_valid_flg = lfs_gj_ctx_file_util.s3_path_dtls_valid_n_create(s3_path_list)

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
expected_src_schema_pay_to_ora,expected_src_schema_pay_to_jde,expected_src_schema_jde,expected_src_schema_ora,csv_schema,source,ingestion_subject='','','','','','',''

expected_src_schema_list=[]

for config in config_tbl_response:
    v_id_key = str(config['ID-Key'])
    print("id_key:::{}".format(v_id_key))
    expected_src_schema_list.append(str(config['expected_src_schema']).split(','))
    csv_schema = str(config['csv_schema'])
    source = str(config['source'])
    ingestion_subject = str(config['ingestion_subject'])


print("expected_src_schema_list length=",len(expected_src_schema_list))
csv_schema_list =  list(csv_schema.split(','))
print("csv_schema_list=",csv_schema_list)

################Get process ingestion information from lfs-lh-gtn-execution-log dynamodb table#######################
print("{}-{}".format(v_log_table,source))
log_tbl_response = lfs_gj_ctx_file_util.get_process_ingest_file_list(v_log_table, source.lower(), ingestion_subject)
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
    file_header_line_position=0
    jump_to_error_flag=False
    
    if ".xlsx" in log_items['raw_file_name']:
        print("============>> File Extension seems to be .xlsx ==============>>> ")
        raw_file_folder_Name = log_items['raw_folder_Name']
        raw_file_name = log_items['raw_file_name']
        src_file_name = log_items['src_file_name']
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
            ##raw_xl_df = pd.read_excel(input_path, na_filter=False)
            ##,header=header_line_marker
            try:
                raw_xl_df = pd.read_excel(input_path, sheet_name='Main Page_1',header=file_header_line_position, na_filter=False)
            except Exception as e1:
                print("1st level Exception e1: {}".format(e1))
                try:
                    raw_xl_df = pd.read_excel(input_path, sheet_name='page',header=file_header_line_position, na_filter=False)
                except Exception as e2:
                    print("2nd level Exception e2: {}".format(e2))
                    try:
                        raw_xl_df = pd.read_excel(input_path, sheet_name='Sheet1',header=file_header_line_position, na_filter=False)
                    except Exception as e3:
                        print("3rd level Exception e3: {}".format(e3))
                        jump_to_error_flag=True
                        schema_valid_flg="N"
                        xl_col_list=['NA']
            
            
            logdatetime = str(datetime.today().strftime("%Y-%m-%d-%H:%M:%S"))
            csv_file_arry = src_file_name.split(".")
            process_file_name = str(csv_file_arry[0])+"_"+logdatetime+".csv"
            process_folder_name = str(v_s3_process_bkt_name)+"/"+str(v_process_bkt_key)
            csv_path = str(v_process_bkt_key)+str(csv_file_arry[0])+"_"+logdatetime+".csv"
                
            if jump_to_error_flag is False:
                ##xl_col_list = list(raw_xl_df.columns.values)
                xl_col_list = [str(e) for e in list(raw_xl_df.columns.values) if 'unnamed:' not in str(e).lower()]
                print("xl_col_list: ",xl_col_list)
                    

                ################Validate the raw ingested file schema#######################
                ##schema_valid_flg = lfs_gj_ctx_file_util.schema_validation_flg(pay_to_jde_schema_list,pay_to_ora_schema_list,jde_schema_list,ora_schema_list,xl_col_list)
                
                is_mandatory_columns_present_flag = lfs_gj_ctx_file_util.is_mandatory_columns_present(xl_col_list,v_mandatory_columns_list)
                print("is_mandatory_columns_present_flag:",is_mandatory_columns_present_flag)
            
                if is_mandatory_columns_present_flag is True:
                    schema_valid_flg,missing_nonkey_columns_closest,closest_full_schema = lfs_gj_ctx_file_util.schema_validation_flg(expected_src_schema_list,xl_col_list,v_mandatory_columns_list)            
                    print("Initial schema_valid_flg calculation value:",schema_valid_flg)
                    
                else:
                    file_header_line_position_second_try=1
                    try:
                        raw_xl_df = pd.read_excel(input_path, sheet_name='Main Page_1',header=file_header_line_position_second_try, na_filter=False)
                    except Exception as e1:
                        print("1st level Exception e1: {}".format(e1))
                        try:
                            raw_xl_df = pd.read_excel(input_path, sheet_name='page',header=file_header_line_position_second_try, na_filter=False)
                        except Exception as e2:
                            print("2nd level Exception e2: {}".format(e2))
                            raw_xl_df = pd.read_excel(input_path, sheet_name='Sheet1',header=file_header_line_position_second_try, na_filter=False)
                            
                    
                    ##xl_col_list = list(raw_xl_df.columns.values)
                    xl_col_list = [str(e) for e in list(raw_xl_df.columns.values) if 'unnamed:' not in str(e).lower()]
                    print("2nd Try with next record as header : xl_col_list: ",xl_col_list)
                    schema_valid_flg,missing_nonkey_columns_closest,closest_full_schema = lfs_gj_ctx_file_util.schema_validation_flg(expected_src_schema_list,xl_col_list,v_mandatory_columns_list)
                    
                    if schema_valid_flg != "N":
                        file_header_line_position=file_header_line_position_second_try
                

                print("raw_file_name: {raw_file_name},schema_valid_flg : {schema_valid_flg},xl_col_list: {xl_col_list}".format(raw_file_name=raw_file_name,schema_valid_flg=schema_valid_flg,xl_col_list=xl_col_list))
                print("closest_full_schema:",closest_full_schema)
                
                
            if schema_valid_flg == "N":
                closest_full_schema=csv_schema_list
                    
            process_update_items = {'id_key': id_key,'glue_process_job_id': v_glue_ingest_job_id,'glue_process_job_run_id': v_job_id,'process_file_name': process_file_name,'process_folder_name': process_folder_name,'process_start_time': start_timestamp,'table_name': v_log_table,'src_file_name': src_file_name, 'expected_schema': closest_full_schema,'src_schema': xl_col_list}
           
            if schema_valid_flg == "Y":
                print("Schema is Fully Present..in the incoming file..!!")
                
                ##raw_xl_dataset = pd.read_excel(input_path, na_filter=False, index_col=0)
                ##try:
                ##    raw_xl_dataset = pd.read_excel(input_path, sheet_name='Main Page_1',header=file_header_line_position, na_filter=False)
                ##except Exception:
                ##    print("For Full Match, Exception catched, so checking with another worksheet Name")
                ##    raw_xl_dataset = pd.read_excel(input_path, sheet_name='page',header=file_header_line_position, na_filter=False)
                ##
                try:
                    raw_xl_dataset = pd.read_excel(input_path, sheet_name='Main Page_1',header=file_header_line_position, na_filter=False)
                except Exception as e1:
                    print("1st level Exception e1: {}".format(e1))
                    try:
                        raw_xl_dataset = pd.read_excel(input_path, sheet_name='page',header=file_header_line_position, na_filter=False)
                    except Exception as e2:
                        print("2nd level Exception e2: {}".format(e2))
                        try:
                            raw_xl_dataset = pd.read_excel(input_path, sheet_name='Sheet1',header=file_header_line_position, na_filter=False)
                        except Exception as e3:
                            print("3rd level Exception e3: {}".format(e3))
                            raise e3

                ### Drop the index
                raw_xl_dataset=raw_xl_dataset.reset_index(drop=True)
                
                ### Reorder the columns to the desired list of columns, in case the columns are not well in sequence
                raw_xl_dataset=raw_xl_dataset[closest_full_schema]
                
                ##Reassign the standardized schema
                raw_xl_dataset.columns = csv_schema_list
                
                is_process_ingested = 'No'
                s3_ingestion_status,v_raw_ingest_errors = lfs_gj_ctx_file_util.save_as_csv(raw_xl_dataset, v_s3_process_bkt_name, csv_path)
                is_process_ingested = 'Yes'
                if s3_ingestion_status == False:
                    is_process_ingested = 'No'
                    lfs_gj_ctx_file_util.message_content(process_update_items,v_raw_ingest_errors,v_layer_type,v_env)
                ################Prepare process ingestion log information for update into lfs-lh-gtn-execution-log dynamodb table#######################
                process_error = v_raw_ingest_errors
                #print("{}->{}->{}-".format(v_log_table,id_key,raw_ingest_start_time))
                log_error_code,log_error_msg = lfs_gj_ctx_file_util.update_process_log_items(v_log_table, id_key, raw_ingest_start_time, process_update_items, 'PASS', process_error, is_process_ingested)
                if log_error_code == 'ValidationException':
                    lfs_gj_ctx_file_util.message_content(process_update_items,log_error_msg,v_layer_type,v_env)

            elif schema_valid_flg == "P":
                ## This would mean that partially the schema matched without absence of any key columns, means we can still proceed with processing with NULL value assignements to the missing column(s)
                print("Schema matched Partially ,missing column(s) is/are being filled in as NULL")
                
                ##Sending Warning notification 
                v_error="Warning:Schema matched Partially ,missing column(s):{} is/are being filled in as NULL".format(missing_nonkey_columns_closest)
                lfs_gj_ctx_file_util.message_content(process_update_items,v_error,v_layer_type,v_env)
                
                try:
                    raw_xl_dataset = pd.read_excel(input_path, sheet_name='Main Page_1',header=file_header_line_position, na_filter=False) #,index_col=0)
                except Exception:
                    print("For partial Match, Exception catched, so checking with another worksheet Name")
                    raw_xl_dataset = pd.read_excel(input_path, sheet_name='page',header=file_header_line_position, na_filter=False ) #, index_col=0)
                
                ### Drop the index
                raw_xl_dataset=raw_xl_dataset.reset_index(drop=True)
                print("BEFORE Adding schema:",list(raw_xl_dataset.columns))
                
                ##Add the missing column(s) into the above dataframe
                for col in missing_nonkey_columns_closest:
                    raw_xl_dataset[col] = None
                
                print("AFTER Adding schema:",list(raw_xl_dataset.columns))
                #print("closest_full_schema:",closest_full_schema)
                
                ### Reorder the columns to the desired list of columns, in case the columns are not well in sequence
                raw_xl_dataset=raw_xl_dataset[closest_full_schema]
                
                ##Reassign the standardized schema
                raw_xl_dataset.columns = csv_schema_list
                
                is_process_ingested = 'No'
                s3_ingestion_status,v_raw_ingest_errors = lfs_gj_ctx_file_util.save_as_csv(raw_xl_dataset, v_s3_process_bkt_name, csv_path)
                is_process_ingested = 'Yes'
                if s3_ingestion_status == False:
                    is_process_ingested = 'No'
                    lfs_gj_ctx_file_util.message_content(process_update_items,v_raw_ingest_errors,v_layer_type,v_env)
                ################Prepare process ingestion log information for update into lfs-lh-gtn-execution-log dynamodb table#######################
                process_error = v_raw_ingest_errors
                #print("{}->{}->{}-".format(v_log_table,id_key,raw_ingest_start_time))
                log_error_code,log_error_msg = lfs_gj_ctx_file_util.update_process_log_items(v_log_table, id_key, raw_ingest_start_time, process_update_items, 'PASS', process_error, is_process_ingested)
                if log_error_code == 'ValidationException':
                    lfs_gj_ctx_file_util.message_content(process_update_items,log_error_msg,v_layer_type,v_env)
                    
            else:
                #sftp_unmatched_csv_df.loc[cnt] = [src_file_name, src_file_path, raw_file_name, raw_file_folder_Name]
                incons_files.append(src_file_name)
                process_error = 'DQ Check - Schema Validation Failed'
                is_process_ingested = 'No'
                quality_chk = 'FAIL'
                #####Prepare process ingestion log information for update into lfs-lh-gtn-execution-log dynamodb table#####
                cnt += 1
                lfs_gj_ctx_file_util.message_content(process_update_items,process_error,v_layer_type,v_env)
                log_error_code,log_error_msg = lfs_gj_ctx_file_util.update_process_log_items(v_log_table, id_key, raw_ingest_start_time, process_update_items, quality_chk, process_error, is_process_ingested)
                if log_error_code == 'ValidationException':
                    lfs_gj_ctx_file_util.message_content(process_update_items,log_error_msg,v_layer_type,v_env)
        else:
           lfs_gj_ctx_file_util.message_content(validation_dict,s3_path_error,v_validation_type,v_env) 
    
    elif ".zip" in log_items['raw_file_name']:
        print("File Extension seems to be .zip")
        ##Need to add code here
        #pass
    else:
        print("Unsupported/Uncoded File Extension")
        #pass

#unmatched_csv_path = str(process_bkt_key)+"Invalid_Schema_Breakdown_Rep_Files/Invalid_Schema_Breakdown_Rep_Files_"+str(start_timestamp)+".csv"
#lfs_gj_ctx_file_util.save_as_csv(sftp_unmatched_csv_df, s3_process_bkt_name, unmatched_csv_path)
#lfs_gj_ctx_file_util.message_content(incons_files)
############################################### PROCESS LOGGING ACTIVITY END #######################################################
job.commit()