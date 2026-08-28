import sys
import psycopg2
from awsglue.utils import getResolvedOptions
import datetime
import logging
import boto3
import utility_modules
import pandas as pd
from csv import QUOTE_ALL


args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.info("TESTING check..!!")

def silver_to_gold(v_config_key):
    job_id = args['JOB_NAME']
    logger.info("JOB_ID={job_id}".format(job_id=job_id))
    job_run_id = utility_modules.get_glue_job_run_id(job_id)
    logger.info("JOB_RUN_ID={job_run_id}".format( job_run_id=job_run_id))
    # Split the string by comma
    v_config_keys = v_config_key.split(',')
    logger.info("v_config_keys={v_config_keys}".format(v_config_keys=v_config_keys))

    # Count the number of elements in the list
    count_v_config_key = len(v_config_keys)
    logger.info("count_v_config_key={count_v_config_key}".format(count_v_config_key=count_v_config_key))

    output_data_count=0
    v_key_val,v_raw_ingest_start_time,v_zone,app_name="NA","NA","NA","NA"
    v_error = ""
    v_layer_type = "OUTBOUND"

    
    try:
    
        v_env=args['ENV'].lower().strip()
        print("v_env=",v_env)
        AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV = utility_modules.get_aws_paramteres(v_env)
        current_ts = datetime.datetime.now()
        v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day
        current_ts_formatted2=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        files, v_output_path, v_output_file_name, v_output_file_encoding, v_csv_separator, v_end_zone,latest_record, v_key_val,v_raw_ingest_start_time,app_name,v_error = extract_info_from_config(v_config_keys,job_id,ENV,v_year,v_month,v_day,AWS_ACCOUNT_ID,AWS_REGION_NAME)
        logger.info("Files={files}".format( files=files))
        logger.info("v_key_val to update={v_key_val}".format( v_key_val=v_key_val))
        if files is None:
                    logger.info("{app_name}: Job will not continue as source file path not available. Check process log entry record={record}".format(app_name=app_name, record=latest_record))
                    raise ValueError("Job will not continue as source file path not available. Check process log entry record={record}".format(record=latest_record))
        else:
            if len(files)==1:
                #meaning it's only one config key
                file_to_read= files[0]
            
                logger.info("{app_name}: Source data would be read from: {file_to_read}".format(app_name=app_name, file_to_read=file_to_read))
                try:
                        logger.info("{app_name}: Starting S3 data Fetch".format(app_name=app_name))

                        df_to_write = get_output_df(file_to_read)

                        if df_to_write is not None:                          
                            
                            v_output_file = v_output_path + v_output_file_name
                            output_data_count = df_to_write.shape[0]
                            logger.info("{app_name}: count {output_data_count} completed ".format(app_name=app_name, output_data_count=output_data_count))

                            df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)
                            logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                            #process_update_items['process_file_name'] = v_output_file_name

                except Exception as e:
                    v_error = str(e)
                    v_output_path = ""
                    output_data_count = 0
                    logger.error("{app_name}: ERROR Captured v_error:{v_error}, error={e}".format(app_name=app_name, v_error=v_error, e=e))

            else:
                #config keys have multiple files we need to do the merge
                try:
                    logger.info("{app_name}: Starting S3 data Fetch".format(app_name=app_name))
                    df_to_write = create_gold_output_dataframe_for_pull_files(files)
                    if df_to_write is not None:                          
                            
                            v_output_file = v_output_path + v_output_file_name
                            output_data_count = df_to_write.shape[0]
                            logger.info("{app_name}: count {output_data_count} completed ".format(app_name=app_name, output_data_count=output_data_count))

                            df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)
                            logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))

                except Exception as e:
                    v_error = str(e)
                    v_output_path = ""
                    output_data_count = 0
                    logger.error("{app_name}: ERROR Captured v_error:{v_error}, error={e}".format(app_name=app_name, v_error=v_error, e=e))

                    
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
        v_raw_folder_name ="Pull Files in US Cash Silver"
        update_info_dict={'ID-Key':v_key_val,'raw_ingest_start_time':v_raw_ingest_start_time,'raw_folder_Name': v_raw_folder_name,'raw_ingest_errors':v_error_short,'raw_data_count':output_data_count}
        response_code,attribute_changed_value = utility_modules.process_log_updation(update_info_dict,v_end_zone)
        logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name,response_code=response_code,attribute_changed_value=attribute_changed_value))

        if v_error != "":
            #utility_modules.message_content(redshift_update_items, v_error, v_layer_type,v_env)
            raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,v_error=v_error))
        ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    except Exception as e:
        v_error=str(e)
        v_output_path=""
        output_data_count=0
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name,v_error=v_error))
        #print("process_log_updation: ERROR Captured during actual data Update:{}".format(e))
        #raise e 

                    
    if v_error != "":
        #utility_modules.message_content(redshift_update_items, v_error, v_layer_type,v_env)
        update_info_dict={'ID-Key':v_key_val,'raw_ingest_start_time':v_raw_ingest_start_time,'raw_folder_Name': v_raw_folder_name,'raw_ingest_errors':v_error_short,'raw_data_count':output_data_count}
        response_code,attribute_changed_value = utility_modules.process_log_updation(update_info_dict,v_end_zone)
        logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name,response_code=response_code,attribute_changed_value=attribute_changed_value))

        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))
        
                
def get_file_to_read(app_name, record):
    
    v_process_folder_name = record["process_folder_name"]

    if v_process_folder_name == '':
        logger.info("{app_name}: Job will not continue as source folder is not specified. Check raw_folder_name in process log entry.".format(app_name=app_name))
        raise ValueError("Job will not continue as source folder is not available. Check raw_folder_name in process log entry")
    
    v_process_file_name = record['process_file_name']

    
    if v_process_file_name is '':
        logger.info("{app_name}: Job will not continue as source file name is not specified. Check raw_file_name in process log entry.".format(app_name=app_name))
        raise ValueError("Job will not continue as source file name is not available. Check raw_file_name in process log entry")

    if not v_process_folder_name.startswith('s3://'):
        v_process_folder_name = 's3://' + v_process_folder_name

    file_to_read = "{}{}".format(v_process_folder_name, v_process_file_name)
    logger.info("{app_name}: source file to read :{file_to_read}".format(app_name=app_name, file_to_read=file_to_read))

    return file_to_read



def get_output_df(file_to_read):
    df_to_write = None
    if file_to_read is not None:
        if 'goals' in file_to_read:
            df_to_write = create_gold_output_dataframe_for_goals_and_portal_file(file_to_read)
        elif 'portal' in file_to_read:
            df_to_write = create_gold_output_dataframe_for_goals_and_portal_file(file_to_read)

            
    logger.info("source file to read :{file_to_read} has head of {head}".format(file_to_read=file_to_read,head=df_to_write.head()))
  
    return df_to_write


def create_gold_output_dataframe_for_goals_and_portal_file(file):
    df = pd.read_csv(file)
    return df


def create_gold_output_dataframe_for_pull_files(files):
    dfs = []
    for file in files:
        # Read the sheet, skipping the first 9 rows
        df = pd.read_csv(file)
        df.drop('CATEGORY', axis=1 , inplace = True)
        if 'Dollars' in file:
            df['Metric']='Dollar'
        elif 'EQ' in file:
            df['Metric']='EQ Units'
        else:
            df['Metric'] ='Units'

     
        
        dfs.append(df)

    # Concatenate all the DataFrames in the list
    merged_df = pd.concat(dfs, ignore_index=True)
    new_column_order = ['Markets', 'Metric', 'ITEM', 'UPC', 'SUB CATEGORY', 'COMMON CONSUMER NAME',
                'MANUFACTURER', 'BRAND OWNER', 'BRAND', 'BRAND LOW', 'BASE SIZE', 
                'TOTAL SIZE', 'date_in_weeks', 'Value']
    merged_df = merged_df[new_column_order]
    merged_df = merged_df.drop_duplicates()

    return merged_df

def extract_info_from_config(v_config_keys,job_id,ENV,v_year,v_month,v_day,AWS_ACCOUNT_ID,AWS_REGION_NAME):
    files = []
    #files, v_output_path, v_output_file_name, v_output_file_encoding, v_csv_separator, v_end_zone, latest_record, v_key_val,v_raw_ingest_start_time,app_name='','','','','','','','','',''
    v_output_path, v_output_file_name, v_output_file_encoding, v_csv_separator, v_end_zone, latest_record, v_key_val,v_raw_ingest_start_time,app_name='','','','','','','','',''

    #v_config_key = v_config_keys[0]
    try:
        for i in range(len(v_config_keys)):
            v_config_key = v_config_keys[i]
            response = utility_modules.scan_dynamo_config_by_key(v_config_key)
            response_code=response['ResponseMetadata']['HTTPStatusCode']
            if response_code != 200:
                v_error='scan_dynamo_config_by_key fetch has failed for v_config_key={}'.format(v_config_key)
                #raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))
            
            config_records=response['Items']
            if len(config_records) != 1:
                v_error="scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records)
                raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))
                
            
            config_record=config_records[0]
            app_name = config_record["app_name"]
            logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))       

            

            v_data_source = config_record["source"]
            v_ingestion_subject = config_record["ingestion_subject"]
            v_output_file_name = config_record.get('output_file_name', 'output.csv')
            v_zone = config_record["processing_zone"]
            v_wf_name = config_record['wf_name'].format(ENV=ENV)       
            #job_id = args['JOB_NAME']
            logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
            
            job_run_id=utility_modules.get_glue_job_run_id(job_id)
            logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))
            v_error = ""
                #because we don't need different ingestion subject for execution log creation, but need to keep the ingestion subject different to scan the process execution log correctly
            if len(v_config_keys)!=1:
                    #it's only more than one file
                    outbound_ingestion_subject = 'us_cash-nielsen_raw_data-outbound'
            else:
                    outbound_ingestion_subject = v_ingestion_subject.lower()+"-outbound"  
            if i ==0:         
                
                params_dict={'data_source': v_data_source,'ingestion_subject': outbound_ingestion_subject,'job_id': job_id,'job_run_id': job_run_id}    
                metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(params_dict)
                #print("1: ",metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time)
                logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(app_name=app_name,metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))
                
                response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
                logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,response_code=response_code))

            v_zone=config_record["processing_zone"] 

            v_starting_zone = v_zone
            if v_starting_zone.lower() == 'rds_start':
                v_end_zone='rds_end'
            elif v_starting_zone.lower() == 'process_start':
                v_end_zone='process_end'
            elif v_starting_zone.lower() == 'redshift_start':
                v_end_zone='redshift_end'
            elif v_starting_zone=='outbound_start':
                v_end_zone='outbound_end'
            else:
                v_end_zone=v_zone

            logger.info("{app_name}: Starting the pyshell Job in Glue".format(app_name=app_name))
        
            v_base_s3_output_path = config_record["base_s3_output_path"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
            v_output_s3_folder = config_record['output_folder']            
        
            v_process = config_record["redshift_pickup_location"]
            # to scan process item in exection log
            v_key_val_pattern = "{}-{}-".format(v_data_source,v_ingestion_subject)
            logger.info("{app_name}: v_key_val_pattern=[{v_key_val_pattern}]".format(app_name=app_name, v_key_val_pattern=v_key_val_pattern))

            response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)

            if len(records) >= 1:
                print('Test Loop')
                latest_record = max(records, key=lambda x: x['src_create_date'])
                records.clear()
                records.append(latest_record)
                records = records[0]
                v_key_val_process = records["ID-Key"]
                #v_raw_ingest_start_time = records["raw_ingest_start_time"]
                v_process_folder_name=latest_record["process_folder_name"]
                v_process_folder_name = v_process_folder_name.replace("'", "''")
                print("Folder Name updated path:",v_process_folder_name)
                v_dynamic_s3_folder = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
                v_final_s3_folder = "{}{}".format(v_output_s3_folder, v_dynamic_s3_folder)
                v_output_path = "{}/{}".format(v_base_s3_output_path, v_final_s3_folder)
                logger.info("{app_name}: Output file will be written to: {v_output_path}".format(app_name=app_name,v_output_path=v_output_path))

                file_to_read = get_file_to_read(app_name, latest_record)
                files.append(file_to_read)
                v_output_file_encoding = config_record['output_file_encoding']
                v_csv_separator = config_record['csv_separator']
                v_error =''

    except Exception as e:
         #print('ss')
        v_error = str(e)

    return files, v_output_path, v_output_file_name, v_output_file_encoding, v_csv_separator, v_end_zone, latest_record, v_key_val,v_raw_ingest_start_time,app_name, v_error