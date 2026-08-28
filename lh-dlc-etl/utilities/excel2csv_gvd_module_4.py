import logging
import sys
import os
import numpy as np
from awsglue.utils import getResolvedOptions
import json
import subprocess
import datetime
import pandas as pd
import utility_modules
from csv import QUOTE_ALL
import re
import s3fs
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
##################################################################
def insert_process_log(update_info_dict):
    logger.info("Inserting process log with details: {}".format(json.dumps(update_info_dict, indent=2)))
utility_modules.insert_process_log = insert_process_log
######################################################################

def list_s3_objects(bucket_name, prefix):
    try:
        result = subprocess.run(
            ['aws', 's3api', 'list-objects-v2', '--bucket', bucket_name, '--prefix', prefix],
            capture_output=True, text=True, check=True
        )
        response = json.loads(result.stdout)
        files = [content['Key'] for content in response.get('Contents', [])]
        logger.info(f"Files found: {files}")
        return files
    except subprocess.CalledProcessError as e:
        logger.error(f"Error listing S3 objects: {e}")
        raise

################################################################
def get_files_to_read(app_name, latest_record):
    if not latest_record:
        logger.error("latest_record is None or empty")
        raise ValueError("latest_record is None or empty")

    if isinstance(latest_record, dict):
        file_key = latest_record.get('raw_file_name')
        bucket_name = latest_record.get('raw_folder_name')
        if not file_key or not bucket_name:
            logger.error(f"Missing file_key or bucket_name: file_key={file_key}, bucket_name={bucket_name}")
            raise ValueError(f"Missing file_key or bucket_name: file_key={file_key}, bucket_name={bucket_name}")

        file_to_read = f'{bucket_name}{file_key}'
        logger.info(f"Generated file path: {file_to_read}")

        if '}' in file_to_read:
            logger.error(f"Invalid character in file path: {file_to_read}")
            raise ValueError(f"Invalid file path: {file_to_read}")

        return [file_to_read]
    else:
        logger.error(f"latest_record is not a dictionary: {latest_record}")
        raise ValueError(f"latest_record is not a dictionary: {latest_record}")

###############################################################
# Function to handle custom separators and quotes
# Initialize S3 file system
fs = s3fs.S3FileSystem()

def preprocess_file(file_path):
    with fs.open(file_path, 'r', encoding='utf-8') as file:
        # Read lines
        lines = file.readlines()
        
    # Process lines to handle separators and quotes
    processed_lines = []
    for line in lines:
        # Remove leading and trailing quotes, split by '|', and clean up any empty strings
        cleaned_line = re.sub(r'"\s*\|\s*"', '|', line.strip())
        processed_lines.append(cleaned_line)
    
    return processed_lines
###############################################################
def get_output_df(file_to_read):
    '''if len(file_to_read)==1:
        file_to_read=str(file_to_read)'''
    if isinstance(file_to_read, list) and len(file_to_read) == 1:
        file_to_read = file_to_read[0]  # Extract the string element from the list
        file_to_read = str(file_to_read)
    print("file_to_read",file_to_read)
    print("file_to_read len",len(file_to_read))
    print("file_to_read typr",type(file_to_read))
    logger.info(f"Reading file input {file_to_read}")
    if '}' in file_to_read:
        logger.error(f"Invalid character in file path: {file_to_read}")
        raise ValueError(f"Invalid file path: {file_to_read}")

    try:
        file_name = str(str(file_to_read).split('/')[-1].replace(" ", "").rstrip("']"))

        if re.match(r"Users_Nat_urs\d{8}\.csv", file_name, re.IGNORECASE):
            #df = pd.read_csv(file_to_read, encoding='utf-8', sep='|')
            print("file name is nat_users",file_name)
            columns = ["USER_ID", "MSTR_USER", "ROLE", "FIRST_NAME", "LAST_NAME", "FULL_NAME","EMAIL", "REGION_ID", "SECTOR_ID", "COUNTRY_NAME", "HIERARCHY","STATUS_OF_USER", "EDIT"]

            # Read the CSV file and let pandas infer the header
            df = pd.read_csv(file_to_read, sep='|', quotechar='"')
            
            # Ensure the DataFrame has the correct columns
            if len(df.columns) == len(columns):
                df.columns = columns
            else:
                print("Warning: Column count mismatch. Ensure the CSV file has the correct format.")
            
            print('columns', df.columns)
            return df
        elif re.match(r"users_.*_\d{8}\.csv", file_name, re.IGNORECASE):
            print("file name is users_country")
            columns = ["USER_ID", "MSTR_USER", "ROLE", "FIRST_NAME", "LAST_NAME", "FULL_NAME","EMAIL", "REGION_ID", "SECTOR_ID", "COUNTRY_NAME", "HIERARCHY","STATUS_OF_USER", "EDIT"]
            # Preprocess the file
            processed_lines = preprocess_file(file_to_read)

            # Convert the processed lines into a DataFrame
            df = pd.DataFrame([line.split('|') for line in processed_lines[1:]], columns=columns)

            # Remove any leading or trailing quotes from the data
            df = df.applymap(lambda x: x.strip('"') if isinstance(x, str) else x)

            # Convert the DataFrame to a comma-separated CSV format
            print('columns',df.columns)
            return df
            
        elif "lifescan" in file_name.lower():
            logger.info(f"get_output_df: Reading file input ${file_to_read}")
            df = pd.read_excel(file_to_read, engine='openpyxl')
            return df
        elif "mapping" in file_name.lower():
            logger.info(f"get_output_df: Reading file input ${file_to_read}")
            df = pd.read_csv(file_to_read, encoding='utf-8')
            return df
        else: 
            pass
    except FileNotFoundError as e:
        logger.error(f"File not found: {file_to_read}")
        raise
    except pd.errors.EmptyDataError as e:
        logger.error(f"Empty data error: {file_to_read}")
        raise
    except pd.errors.ParserError as e:
        logger.error(f"Parsing error: {file_to_read}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error reading file {file_to_read}: {e}")
        raise
###################################################################################
def excel2csv_processing(v_config_key):
    v_env = args['ENV'].lower().strip()
    logger.info(f"Environment = {v_env}")

    job_id = args['JOB_NAME']
    logger.info(f"JOB_ID={job_id}")

    AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)

    current_ts = datetime.datetime.now()
    v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day

    v_process_start_time = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    logger.info(f"current_ts_formatted = {v_process_start_time}")

    response = utility_modules.scan_dynamo_config_by_key(v_config_key)
    response_code = response['ResponseMetadata']['HTTPStatusCode']
    if response_code != 200:
        raise ValueError(f"scan_dynamo_config_by_key fetch has failed for v_config_key={v_config_key}")

    config_records = response['Items']
    if len(config_records) != 1:
        raise ValueError(f"scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records, config_records={config_records}")

    config_record = config_records[0]

    app_name = config_record["app_name"]
    logger.info(f"{app_name}: JOB_ID={job_id}")

    job_run_id = utility_modules.get_glue_job_run_id(job_id)
    logger.info(f"{app_name}: JOB_RUN_ID={job_run_id}")

    v_data_source = config_record["source"]
    v_ingestion_subject = config_record["ingestion_subject"]
    v_output_file_name = config_record.get('output_file_name', 'output.csv')
    v_zone = config_record["processing_zone"]
    v_starting_zone = v_zone

    if v_starting_zone.lower() == 'rds_start':
        v_end_zone = 'rds_end'
    elif v_starting_zone.lower() == 'process_start':
        v_end_zone = 'process_end'
    else:
        v_end_zone = v_zone

    v_base_s3_output_path = config_record["base_s3_output_path"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
    v_output_s3_folder = config_record['output_folder']
    v_process = config_record["RDS_pickup_location"]

    v_wf_name = config_record["wf_name"].format(ENV=ENV)

    v_error = ""
    v_error_short = ""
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

    logger.info(f"{app_name}: Master Job starting for config-Key: {v_config_key}")
    logger.info(f"{app_name}: v_args:{args}")

    v_key_val_pattern = f"{v_data_source}-{v_ingestion_subject}-"
    logger.info(f"{app_name}: v_key_val_pattern=[{v_key_val_pattern}]")

    response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)
    logger.info(f"{app_name}: scan_process_log response_code: {response_code}")

    fetched_records_count = len(records)
    logger.info(f"{app_name}: Number of config records fetched = {fetched_records_count}")

    if fetched_records_count > 1:
        logger.info('records are:', records)
        
        final_df_row_count = 0

        for record in records:
            v_dynamic_s3_folder = f"year={v_year}/month={v_month}/day={v_day}/"
            v_final_s3_folder = f"{v_output_s3_folder}{v_dynamic_s3_folder}"
            v_output_path = f"{v_base_s3_output_path}/{v_final_s3_folder}"
            logger.info(f"{app_name}: Output file will be written to: {v_output_path}")

            process_update_items['process_folder_name'] = v_output_path

            files_to_read = get_files_to_read(app_name, record)

            v_output_file_encoding = config_record['output_file_encoding']
            v_csv_separator = config_record['csv_separator']

            if not files_to_read:
                logger.info(f"{app_name}: Job will not continue as source file paths are not available. Check process log entry record={record}")
                raise ValueError(f"Job will not continue as source file paths are not available. Check process log entry record={record}")
            print('files_to_read',files_to_read)
            for file_to_read in files_to_read:
                logger.info(f"{app_name}: Source data would be read from: {file_to_read}")
                try:
                    logger.info(f"{app_name}: Starting S3 data Fetch")
                    process_update_items['src_file_name'] = file_to_read
                    print('file_to_read', file_to_read)
 
                    df_to_write = get_output_df(file_to_read)
                    file_name = str(str(file_to_read).split('/')[-1].replace(" ", "").rstrip("']"))
                    if df_to_write is not None:
                        if re.match(r"users_.*_\d{8}\.csv", file_name, re.IGNORECASE):
                            df_to_write = df_to_write.applymap(lambda x: x.strip() if isinstance(x, str) else x)
                            print("head",df_to_write.head())
                            print("columns",df_to_write.columns)
                            df_to_write = df_to_write.drop_duplicates(subset=['USER_ID', 'ROLE', 'COUNTRY_NAME'])
                            columns_to_replace = ['MSTR_USER', 'FIRST_NAME', 'LAST_NAME', 'FULL_NAME', 'EMAIL', 'REGION_ID', 'SECTOR_ID', 'COUNTRY_NAME', 'HIERARCHY']
                            df_to_write[columns_to_replace] = df_to_write[columns_to_replace].replace('', np.nan)
                        
                            # Use file name from path
                            v_output_file = f"{v_output_path}{file_to_read.split('/')[-1]}"
                            df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL, line_terminator='\r\n')
                            logger.info(f"{app_name}: Write to file {v_output_file} completed")
                            process_update_items['process_file_name'] = file_to_read.split('/')[-1]
                            final_df_row_count += df_to_write.shape[0]  # Accumulate row count
                            x=file_to_read.split('/')[-1]
                            record['process_file_name'] = x
                            record['process_folder_name'] = v_output_file
                            record["row_count"] = df_to_write.shape[0]
                            print("1")
                            print(record['process_file_name'])
                            print(record['process_folder_name'])
                            print(record["row_count"])

                except ValueError as ve:
                    logger.error(f"ValueError occurred: {ve}")
                    v_error = str(ve)
                except Exception as e:
                    logger.error(f"Unexpected error processing file {file_to_read}: {e}")
                    v_error = str(e)

        

        # Assuming you need to log each record's result
        for record in records:
            v_key_val = record.get("ID-Key", "unknown")
            v_raw_ingest_start_time = record.get("raw_ingest_start_time", "unknown")
            v_process_data_count = record.get("row_count", "unknown")
            v_process_folder_name = record.get("process_folder_name", "unknown")
            v_process_file_name = record.get("process_file_name", "unknown")
            print("record",record)
           
            if len(v_error) > 500:
                try:
                    logger.error(f"{app_name}: Since ERROR string is more than 500 characters, Trying to parse the error, error:{v_error}")
                    v_error_short = v_error.split("Caused by:")[1].split("at ")[0]
                except Exception as e1:
                    logger.error(f"{app_name}: Unable to parse the error, error:{e1}")
                    try:
                        v_error_short = v_error.split("Trace:")[1].split("Exception:")[1]
                    except Exception as e2:
                        logger.error(f"{app_name}: Unable to parse the error, error:{e2}")
                        v_error_short = v_error[:500]
            else:
                v_error_short = v_error

            update_info_dict = {'ID-Key': v_key_val,
                                'app_name': app_name,
                                'glue_process_job_id': job_id,
                                'glue_process_job_run_id': job_run_id,
                                'raw_ingest_start_time': v_raw_ingest_start_time,
                                'process_folder_name': v_process_folder_name,
                                'process_data_count': v_process_data_count,
                                'process_start_time': v_process_start_time,
                                'error_captured': v_error_short,
                                'layer_type': v_layer_type,
                                'env': v_env,
                                'wf_name': v_wf_name,
                                'raw_folder_name': record['raw_folder_name'],
                                'process_error': v_error_short,
                                'process_file_name': v_process_file_name
                                }
            
            logger.info(f"{app_name}: Inserting process execution log details: {update_info_dict}")

            utility_modules.insert_process_log(update_info_dict)
            response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
            logger.info("{app_name}: process_log_updation response_code={response_code} & attribute_changed_value={attribute_changed_value}".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))

            if v_error != "":
                utility_modules.message_content(process_update_items, v_error, v_layer_type, v_env)
                raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name, v_error=v_error))
        

            if len(v_error) > 0:
                logger.info(f"{app_name}: Master Job will raise Error captured for config-Key:{v_config_key}")
                raise ValueError(v_error)

    elif fetched_records_count==1:
        
           
        # need to pick up the latest record
        latest_record = records[0] # by default 1st record
        if fetched_records_count > 1:
            latest_record = max(records, key=lambda x: x['src_create_date'])

        logger.info("{app_name}: Job will continue for record {record}: ".format(app_name=app_name, record=latest_record))

        # create output file path
        v_dynamic_s3_folder = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
        v_final_s3_folder = "{}{}".format(v_output_s3_folder, v_dynamic_s3_folder)
        v_output_path = "{}/{}".format(v_base_s3_output_path, v_final_s3_folder)
        logger.info("{app_name}: Output file will be written to: {v_output_path}".format(app_name=app_name,v_output_path=v_output_path))

        process_update_items['process_folder_name'] = v_output_path

        # get source file to read
        file_to_read = get_files_to_read(app_name, latest_record)
        print("file_to_read",file_to_read)
        print("file_to_read len",len(file_to_read))
        file_name = str(str(file_to_read).split('/')[-1].replace(" ", "").rstrip("']"))
        print("type",type(file_name))
        print("file_name",file_name)
        print("file_name",file_name.lower())
       

        if "lifescanreport" in file_name.lower():
            v_output_file_encoding = config_record['output_file_encoding']
            v_csv_separator = config_record['csv_separator']

            final_df_row_count = 0
            if file_to_read is None:
                logger.info("{app_name}: Job will not continue as source file path not available. Check process log entry record={record}".format(app_name=app_name, record=latest_record))
                raise ValueError("Job will not continue as source file path not available. Check process log entry record={record}".format(record=latest_record))
            else:
                logger.info("{app_name}: Source data would be read from: {file_to_read}".format(app_name=app_name, file_to_read=file_to_read))
                try:
                    logger.info("{app_name}: Starting S3 data Fetch".format(app_name=app_name))
                    process_update_items['src_file_name'] = file_to_read

                    df_to_write = get_output_df(file_to_read)
                    if df_to_write is not None:
                        df_to_write = df_to_write.applymap(lambda x: x.strip() if isinstance(x, str) else x)
                        # Convert 'periods' column to datetime format
                        df_to_write['Periods'] = pd.to_datetime(df_to_write['Periods'].str.extract(r'(\d{2}/\d{2}/\d{2})')[0], format='%m/%d/%y')
                        # Convert to the desired format
                        df_to_write['Periods'] = df_to_write['Periods'].dt.strftime('%Y-%m-%d')
                        print("after datetime change",df_to_write.head())

                        # Convert UPC column to string
                        df_to_write['UPC'] = df_to_write['UPC'].astype(str)

                        # Replace 'nan' and 'na' with empty strings
                        df_to_write['UPC'] = df_to_write['UPC'].replace(['nan', 'na'], '')

                        # Replace '.0' with an empty string
                        df_to_write['UPC'] = df_to_write['UPC'].str.replace('.0', '', regex=False)

                        # Fill NaN values with empty strings
                        df_to_write['UPC'] = df_to_write['UPC'].fillna('')

                        # Left-pad UPC column with zeros to ensure 12 digits
                        df_to_write['UPC'] = df_to_write['UPC'].apply(lambda x: x.zfill(12))
                        
                        # Convert empty values to 0 in specified columns
                        columns_to_convert = ['EQ', '$', 'Units']
                        df_to_write[columns_to_convert] = df_to_write[columns_to_convert].fillna('0')
                        df_to_write.rename(columns={
                                    "Markets":"markets",
                                    "Periods":"periods",
                                    'CATEGORY':'category',
                                    'SUB CATEGORY': 'sub_category',
                                    'BRAND OWNER': 'brand_owner',
                                    "BRAND":"brand",
                                    'BRAND LOW': 'brand_low',
                                    'BASE SIZE': 'base_size',
                                    'IM MULTI CHAR': 'im_multi_char',
                                    "ITEM":"item",
                                    "UPC":"upc",
                                    "COMMON CONSUMER NAME": "common_consumer_name",
                                    "TOTAL SIZE":"total_size",
                                    "Units":"units",
                                    "$":"dollars",
                                    "EQ":"eq",  
                                                        
                                }, inplace=True)
                        #df_to_write['im_multi_char'] = df_to_write['im_multi_char'].astype(int)
                        # Convert 'im_multi_char' to remove decimals but keep as strings, and handle NaN
                        df_to_write['im_multi_char'] = df_to_write['im_multi_char'].apply(lambda x: '{:.0f}'.format(x) if pd.notna(x)  else x)

                        print("after change",df_to_write.head())
                        # add new column
                
                        file_name_used = str(str(file_to_read).split('/')[-1].rstrip("'.xlsx]"))

                        # Extract the date (last 6 digits before .xlsx)
                        date_pattern = re.search(r"(\d{6})", file_name_used)

                        if date_pattern:
                            # Extract the date in yymmdd format
                            yymmdd_date = date_pattern.group(1)
                            
                            # Convert to yyyy_mm_dd format (assuming yymmdd is in the format like 081024 -> 2024-08-10)
                            formatted_date = f"20{yymmdd_date[4:6]}_{yymmdd_date[0:2]}_{yymmdd_date[2:4]}"

                            # Create the new filename by appending the formatted date at the start
                            new_file_name = f"{formatted_date}{file_name_used}"

                            print(new_file_name)
                        else:
                            print("No date found in the file name.")
                        df_to_write["file_name"] = new_file_name +".csv"

                        new_file_name_csv = new_file_name +".csv"
                        v_output_file = v_output_path + new_file_name_csv
                        print("v_output_file",v_output_file)
                        final_df_row_count = df_to_write.shape[0]
                        df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL, line_terminator='\r\n')
                        logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                        process_update_items['process_file_name'] = v_output_file_name

                except Exception as e:
                    v_error = str(e)
                    v_output_path = ""
                    final_df_row_count = 0
                    logger.error("{app_name}: ERROR Captured v_error:{v_error}, error={e}".format(app_name=app_name, v_error=v_error, e=e))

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
            v_process_data_count = final_df_row_count

            record = latest_record
            v_key_val = record["ID-Key"]
            v_raw_ingest_start_time = record["raw_ingest_start_time"]
            update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                                'raw_folder_name': record['raw_folder_name'],
                                'glue_process_job_id': job_id, 'glue_process_job_run_id': job_run_id,
                                'process_folder_name': v_process_folder_name, 'process_error': v_error_short,
                                'process_file_name': v_output_file_name,
                                'process_data_count': v_process_data_count, 'process_start_time': v_process_start_time}
            response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
            logger.info("{app_name}: process_log_updation response_code={response_code} & attribute_changed_value={attribute_changed_value}".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))

            if v_error != "":
                utility_modules.message_content(process_update_items, v_error, v_layer_type, v_env)
                raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name, v_error=v_error))
        
        elif "mapping" in file_name.lower():

            v_output_file_encoding = config_record['output_file_encoding']
            v_csv_separator = config_record['csv_separator']

            final_df_row_count = 0
            if file_to_read is None:
                logger.info("{app_name}: Job will not continue as source file path not available. Check process log entry record={record}".format(app_name=app_name, record=latest_record))
                raise ValueError("Job will not continue as source file path not available. Check process log entry record={record}".format(record=latest_record))
            else:
                logger.info("{app_name}: Source data would be read from: {file_to_read}".format(app_name=app_name, file_to_read=file_to_read))
                try:
                    logger.info("{app_name}: Starting S3 data Fetch".format(app_name=app_name))
                    process_update_items['src_file_name'] = file_to_read

                    df_to_write = get_output_df(file_to_read)
                    if df_to_write is not None:
                        df_to_write = df_to_write.applymap(lambda x: x.strip() if isinstance(x, str) else x)
                        if 'chanel' in df_to_write.columns:
                            df_to_write = df_to_write.rename(columns={'chanel': 'channel'})
                        df_to_write = df_to_write.rename(columns={'Global_manufacturer_detail': 'Global_manufacturer'})
                        # add new column
                        if isinstance(file_to_read, list) and len(file_to_read) == 1:
                            file_to_use = file_to_read[0]  # Extract the string element from the list
                            file_to_use  = str(file_to_use)
                        file_name_needed = file_to_use.split('/')[-1]
                        df_to_write["file_name"] = file_name_needed
                        v_output_file = v_output_path + v_output_file_name
                        final_df_row_count = df_to_write.shape[0]
                        df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL, line_terminator='\r\n')
                        logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                        process_update_items['process_file_name'] = v_output_file_name

                except Exception as e:
                    v_error = str(e)
                    v_output_path = ""
                    final_df_row_count = 0
                    logger.error("{app_name}: ERROR Captured v_error:{v_error}, error={e}".format(app_name=app_name, v_error=v_error, e=e))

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
            v_process_data_count = final_df_row_count

            record = latest_record
            v_key_val = record["ID-Key"]
            v_raw_ingest_start_time = record["raw_ingest_start_time"]
            update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                                'raw_folder_name': record['raw_folder_name'],
                                'glue_process_job_id': job_id, 'glue_process_job_run_id': job_run_id,
                                'process_folder_name': v_process_folder_name, 'process_error': v_error_short,
                                'process_file_name': v_output_file_name,
                                'process_data_count': v_process_data_count, 'process_start_time': v_process_start_time}
            response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
            logger.info("{app_name}: process_log_updation response_code={response_code} & attribute_changed_value={attribute_changed_value}".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))

            if v_error != "":
                utility_modules.message_content(process_update_items, v_error, v_layer_type, v_env)
                raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name, v_error=v_error))
        elif re.match(r"Users_Nat_urs\d{8}\.csv", file_name, re.IGNORECASE):

            v_output_file_encoding = config_record['output_file_encoding']
            v_csv_separator = config_record['csv_separator']

            final_df_row_count = 0
            if file_to_read is None:
                logger.info("{app_name}: Job will not continue as source file path not available. Check process log entry record={record}".format(app_name=app_name, record=latest_record))
                raise ValueError("Job will not continue as source file path not available. Check process log entry record={record}".format(record=latest_record))
            else:
                logger.info("{app_name}: Source data would be read from: {file_to_read}".format(app_name=app_name, file_to_read=file_to_read))
                try:
                    logger.info("{app_name}: Starting S3 data Fetch".format(app_name=app_name))
                    process_update_items['src_file_name'] = file_to_read

                    df_to_write = get_output_df(file_to_read)
                    if df_to_write is not None:
                        df_to_write = df_to_write.applymap(lambda x: x.strip() if isinstance(x, str) else x)


                        print("head",df_to_write.head())
                        print("columns",df_to_write.columns)
                        df_to_write = df_to_write.drop_duplicates(subset=['USER_ID', 'ROLE', 'COUNTRY_NAME'])

                        columns_to_replace = ['MSTR_USER', 'FIRST_NAME', 'LAST_NAME', 'FULL_NAME', 'EMAIL', 'REGION_ID', 'SECTOR_ID', 'COUNTRY_NAME', 'HIERARCHY']

                        # Replace empty strings or strings with only whitespace with NaN in specific columns
                        df_to_write[columns_to_replace] = df_to_write[columns_to_replace].applymap(lambda x: np.nan if isinstance(x, str) and x.strip() == "" else x)

                    
                        # Use file name from path
                        if isinstance(file_to_read, list) and len(file_to_read) == 1:
                            file_to_use = file_to_read[0]  # Extract the string element from the list
                            file_to_use  = str(file_to_use)
                        file_name_needed = file_to_use.split('/')[-1]
                        
                        v_output_file = v_output_path + v_output_file_name
                        final_df_row_count = df_to_write.shape[0]
                        df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL, line_terminator='\r\n')
                        logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                        process_update_items['process_file_name'] = v_output_file_name

                except Exception as e:
                    v_error = str(e)
                    v_output_path = ""
                    final_df_row_count = 0
                    logger.error("{app_name}: ERROR Captured v_error:{v_error}, error={e}".format(app_name=app_name, v_error=v_error, e=e))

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
            v_process_data_count = final_df_row_count

            record = latest_record
            v_key_val = record["ID-Key"]
            v_raw_ingest_start_time = record["raw_ingest_start_time"]
            update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                                'raw_folder_name': record['raw_folder_name'],
                                'glue_process_job_id': job_id, 'glue_process_job_run_id': job_run_id,
                                'process_folder_name': v_process_folder_name, 'process_error': v_error_short,
                                'process_file_name': v_output_file_name,
                                'process_data_count': v_process_data_count, 'process_start_time': v_process_start_time}
            response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
            logger.info("{app_name}: process_log_updation response_code={response_code} & attribute_changed_value={attribute_changed_value}".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))

            if v_error != "":
                utility_modules.message_content(process_update_items, v_error, v_layer_type, v_env)
                raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name, v_error=v_error))
        
        
        
        elif re.match(r"users_.*_\d{8}\.csv", file_name, re.IGNORECASE):
            logger.info('records are:', records)
        
            final_df_row_count = 0

            for record in records:
                v_dynamic_s3_folder = f"year={v_year}/month={v_month}/day={v_day}/"
                v_final_s3_folder = f"{v_output_s3_folder}{v_dynamic_s3_folder}"
                v_output_path = f"{v_base_s3_output_path}/{v_final_s3_folder}"
                logger.info(f"{app_name}: Output file will be written to: {v_output_path}")

                process_update_items['process_folder_name'] = v_output_path

                files_to_read = get_files_to_read(app_name, record)

                v_output_file_encoding = config_record['output_file_encoding']
                v_csv_separator = config_record['csv_separator']
                if not files_to_read:
                    logger.info(f"{app_name}: Job will not continue as source file paths are not available. Check process log entry record={record}")
                    raise ValueError(f"Job will not continue as source file paths are not available. Check process log entry record={record}")
                print('files_to_read',files_to_read)
                for file_to_read in files_to_read:
                    logger.info(f"{app_name}: Source data would be read from: {file_to_read}")
                    try:
                        logger.info(f"{app_name}: Starting S3 data Fetch")
                        process_update_items['src_file_name'] = file_to_read
                        print('file_to_read', file_to_read)
     
                        df_to_write = get_output_df(file_to_read)
                        file_name = str(str(file_to_read).split('/')[-1].replace(" ", "").rstrip("']"))
                        if df_to_write is not None:
                            if re.match(r"users_.*_\d{8}\.csv", file_name, re.IGNORECASE):
                                df_to_write = df_to_write.applymap(lambda x: x.strip() if isinstance(x, str) else x)
                                print("head",df_to_write.head())
                                print("columns",df_to_write.columns)
                                df_to_write = df_to_write.drop_duplicates(subset=['USER_ID', 'ROLE', 'COUNTRY_NAME'])
                                columns_to_replace = ['MSTR_USER', 'FIRST_NAME', 'LAST_NAME', 'FULL_NAME', 'EMAIL', 'REGION_ID', 'SECTOR_ID', 'COUNTRY_NAME', 'HIERARCHY']
                                df_to_write[columns_to_replace] = df_to_write[columns_to_replace].replace('', np.nan)
                            
                                # Use file name from path
                                v_output_file = f"{v_output_path}{file_to_read.split('/')[-1]}"
                                df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL, line_terminator='\r\n')
                                logger.info(f"{app_name}: Write to file {v_output_file} completed")
                                process_update_items['process_file_name'] = file_to_read.split('/')[-1]
                                final_df_row_count += df_to_write.shape[0]  # Accumulate row count
                                x=file_to_read.split('/')[-1]
                                record['process_file_name'] = x
                                record['process_folder_name'] = v_output_file
                                record["row_count"] = df_to_write.shape[0]
                                print("1")
                                print(record['process_file_name'])
                                print(record['process_folder_name'])
                                print(record["row_count"])

                    except ValueError as ve:
                        logger.error(f"ValueError occurred: {ve}")
                        v_error = str(ve)
                    except Exception as e:
                        logger.error(f"Unexpected error processing file {file_to_read}: {e}")
                        v_error = str(e)

            

            # Assuming you need to log each record's result
            for record in records:
                v_key_val = record.get("ID-Key", "unknown")
                v_raw_ingest_start_time = record.get("raw_ingest_start_time", "unknown")
                v_process_data_count = record.get("row_count", "unknown")
                v_process_folder_name = record.get("process_folder_name", "unknown")
                v_process_file_name = record.get("process_file_name", "unknown")
                print("record",record)
               
                if len(v_error) > 500:
                    try:
                        logger.error(f"{app_name}: Since ERROR string is more than 500 characters, Trying to parse the error, error:{v_error}")
                        v_error_short = v_error.split("Caused by:")[1].split("at ")[0]
                    except Exception as e1:
                        logger.error(f"{app_name}: Unable to parse the error, error:{e1}")
                        try:
                            v_error_short = v_error.split("Trace:")[1].split("Exception:")[1]
                        except Exception as e2:
                            logger.error(f"{app_name}: Unable to parse the error, error:{e2}")
                            v_error_short = v_error[:500]
                else:
                    v_error_short = v_error

                update_info_dict = {'ID-Key': v_key_val,
                                    'app_name': app_name,
                                    'glue_process_job_id': job_id,
                                    'glue_process_job_run_id': job_run_id,
                                    'raw_ingest_start_time': v_raw_ingest_start_time,
                                    'process_folder_name': v_process_folder_name,
                                    'process_data_count': v_process_data_count,
                                    'process_start_time': v_process_start_time,
                                    'error_captured': v_error_short,
                                    'layer_type': v_layer_type,
                                    'env': v_env,
                                    'wf_name': v_wf_name,
                                    'raw_folder_name': record['raw_folder_name'],
                                    'process_error': v_error_short,
                                    'process_file_name': v_process_file_name
                                    }
                
                logger.info(f"{app_name}: Inserting process execution log details: {update_info_dict}")

                utility_modules.insert_process_log(update_info_dict)
                response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
                logger.info("{app_name}: process_log_updation response_code={response_code} & attribute_changed_value={attribute_changed_value}".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))

                if v_error != "":
                    utility_modules.message_content(process_update_items, v_error, v_layer_type, v_env)
                    raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name, v_error=v_error))
            

                if len(v_error) > 0:
                    logger.info(f"{app_name}: Master Job will raise Error captured for config-Key:{v_config_key}")
                    raise ValueError(v_error)

        
        

        else:
            pass
    else:
        v_error = "Warning: Input file not found for processing"
        utility_modules.message_content(process_update_items, v_error, v_layer_type, v_env)

    logger.info(f"{app_name}: Job completed for config-Key:{v_config_key}")