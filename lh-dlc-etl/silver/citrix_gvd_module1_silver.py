####################################
# Convert Excel sheet docs to CSV
####################################

import logging
import sys

from awsglue.utils import getResolvedOptions

import datetime
from datetime import date
import pandas as pd
import numpy as np 
import utility_modules
from csv import QUOTE_ALL

args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])

logger = logging.getLogger()
logger.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

def rename_file(old_filename):
  import os
  new_filename, _ = os.path.splitext(old_filename)
  new_filename += ".csv"
  return new_filename

def excel2csv_processing(v_config_key):
    v_env = args['ENV'].lower().strip()
    logger.info("Environment = {v_env}".format(v_env=v_env))

    job_id = args['JOB_NAME']
    logger.info("JOB_ID={job_id}".format(job_id=job_id))

    AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)

    current_ts = datetime.datetime.now()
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
    #v_output_file_name = config_record.get('output_file_name', 'output.csv')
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

    logger.info("{app_name}: Master Job starting for config-Key: {v_config_key} ".format(app_name=app_name,v_config_key=v_config_key))
    logger.info("{app_name}: v_args:{v_args}".format(app_name=app_name, v_args=args))

    v_key_val_pattern = "{}-{}-".format(v_data_source, v_ingestion_subject)
    logger.info("{app_name}: v_key_val_pattern=[{v_key_val_pattern}]".format(app_name=app_name,v_key_val_pattern=v_key_val_pattern))

    response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)
    logger.info("{app_name}: scan_process_log response_code: {response_code} ".format(app_name=app_name,response_code=response_code))

    fetched_records_count = len(records)
    logger.info("{app_name}: Number of config records fetched = {fetched_records_count}".format(app_name=app_name,fetched_records_count=fetched_records_count))



    if fetched_records_count > 0:
        # need to pick up the latest record
        for iterate in range(fetched_records_count):
            response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)
            latest_record = records[0] # by default 1st record
            v_output_file_name_src=latest_record['raw_file_name']
            v_output_file_name=rename_file(v_output_file_name_src)

            logger.info("{app_name}: Job will continue for record {record}: ".format(app_name=app_name, record=latest_record))

            # create output file path
            v_dynamic_s3_folder = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
            v_final_s3_folder = "{}{}".format(v_output_s3_folder, v_dynamic_s3_folder)
            v_output_path = "{}/{}".format(v_base_s3_output_path, v_final_s3_folder)
            logger.info("{app_name}: Output file will be written to: {v_output_path}".format(app_name=app_name,v_output_path=v_output_path))

            process_update_items['process_folder_name'] = v_output_path

            # get source file to read
            file_to_read,v_file_name = get_file_to_read(app_name, latest_record)
            v_output_file=" "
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
                        if 'IMS_Zones' in file_to_read:
                            df_reordered=data_formatting_for_IMS_zones(df_to_write,v_file_name)
                            v_output_file = v_output_path + v_output_file_name
                            final_df_row_count = df_reordered.shape[0]
                            df_reordered.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)
                        #, line_terminator='\r\n'
                        if 'Geo-location' in file_to_read:
                            df_to_write=data_formatting_for_geo_location(df_to_write,v_file_name)
                            v_output_file = v_output_path + v_output_file_name
                            final_df_row_count = df_to_write.shape[0]
                            df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)
                        if 'Global Mapping Volume' in file_to_read:
                            df_to_write = create_silver_output_dataframe_for_mapping_file(file_to_read,v_file_name)
                            v_output_file = v_output_path + v_output_file_name
                            final_df_row_count = df_to_write.shape[0]
                            df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)
                        logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                        process_update_items['process_file_name'] = v_output_file_name
                    else:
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

            v_process_folder_name = v_output_file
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
    else:
        ##Sending Warning notification
        v_error = "Warning:Input file not found for processing"
        utility_modules.message_content(process_update_items, v_error, v_layer_type, v_env)

    logger.info("{app_name}: Job completed for config-Key:{v_config_key}".format(app_name=app_name,v_config_key=v_config_key))


def get_file_to_read(app_name, record):
    v_raw_folder_name = record["raw_folder_name"]
    if v_raw_folder_name == '':
        logger.info("{app_name}: Job will not continue as source folder is not specified. Check raw_folder_name in process log entry.".format(app_name=app_name))
        raise ValueError("Job will not continue as source folder is not available. Check raw_folder_name in process log entry")

    v_raw_file_name = record['raw_file_name']
    if v_raw_file_name == '':
        logger.info("{app_name}: Job will not continue as source file name is not specified. Check raw_file_name in process log entry.".format(app_name=app_name))
        raise ValueError("Job will not continue as source file name is not available. Check raw_file_name in process log entry")

    if not v_raw_folder_name.startswith('s3://'):
        v_raw_folder_name = 's3://' + v_raw_folder_name

    file_to_read = "{}{}".format(v_raw_folder_name, v_raw_file_name)
    logger.info("{app_name}: source file to read :{file_to_read}".format(app_name=app_name, file_to_read=file_to_read))

    return file_to_read,v_raw_file_name


def get_output_df(file_to_read):
    df = None
    logger.info(f"get_output_df: Reading file input ${file_to_read}")
    if file_to_read is not None:
        df = pd.read_excel(file_to_read,dtype=str)
    return df


def create_silver_output_dataframe_for_mapping_file(file,v_file_name):
    excel_file = pd.ExcelFile(file,engine='calamine')
    dfs = []
# Loop through each sheet name
    for sheet_name in excel_file.sheet_names:
        if (sheet_name == 'IQVIA') or (sheet_name == 'HMR-Spain') or (sheet_name == 'HMR-Portugal') or (sheet_name == 'Intelli'):
            df = pd.read_excel(file, sheet_name=sheet_name,engine="calamine")
            dfs.append(df)
    # Concatenate all the DataFrames in the list
    merged_df = pd.concat(dfs, ignore_index=True)
    columns_to_check = ['Vendor', 'Country', 'Vendor Manufacturer', 'Vendor brand', 'Vendor product'] 
    merged_df.drop_duplicates(subset=columns_to_check, keep='first', inplace=True)
    current_ts = datetime.datetime.now()
    insert_dt = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    merged_df["insert_date"] = insert_dt
    merged_df["file_name"] = v_file_name
    return merged_df

def data_formatting_for_geo_location(df_to_write,v_file_name):
    if df_to_write is not None:
        #Skip empty rows
        df_to_write.dropna(how='all', inplace=True)
        #Trim all columns
        #df_to_write = df_to_write.applymap(lambda x: x.strip() if isinstance(x, str) else x)
        #Replace new line characters in specific columns
        columns_to_clean = ['Geo Lowest Level', 'Brick']
        df_to_write[columns_to_clean] = df_to_write[columns_to_clean].replace(r'\r?\n', ' ', regex=True)
        #Replace EMPTY with NULL in Column ZoneLevel4
        #add new column
        df_to_write["insert_date"] = date.today().strftime('%Y-%m-%d')
        df_to_write["file_name"] = v_file_name
    return df_to_write

def data_formatting_for_IMS_zones(df_to_write,v_file_name):
    if df_to_write is not None:
        #Skip empty rows
        df_to_write.dropna(how='all', inplace=True)
        #Trim all columns
        df_to_write = df_to_write.applymap(lambda x: x.strip() if isinstance(x, str) else x)
        #Replace new line characters in specific columns
        columns_to_clean = ['GeoLowestLevel', 'Brick']
        df_to_write[columns_to_clean] = df_to_write[columns_to_clean].replace(r'\r?\n', ' ', regex=True)
        #Replace EMPTY with NULL in Column ZoneLevel4
        df_to_write['ZoneLevel4_Id'].replace('EMPTY', np.nan, inplace=True)
        df_to_write['Factor'] = df_to_write['Factor'].apply(convert_to_percentage)
        # add new column
        df_to_write["insert_date"] = date.today().strftime('%Y-%m-%d')
        df_to_write["file_name"] = v_file_name
        if 'Brick' in df_to_write.columns:
            # Get list of current columns excluding 'brick'
            other_columns = [col for col in df_to_write.columns if col != 'Brick']
            # Reorder columns putting 'brick' last
            new_column_order = other_columns + ['Brick']
            # Create a DataFrame with reordered columns
            df_reordered = df_to_write[new_column_order]
    return df_reordered   

def convert_to_percentage(value):
    # Handle strings with '%' symbol
    if isinstance(value, str):
        value = value.replace('%', '')
    
    # Convert to float if possible
    try:
        value = float(value)
    except (TypeError, ValueError):
        return str(value)  # Return unchanged if conversion fails
    
    # Convert to percentage based on conditions
    if 0.01 <= value < 1:
        return f"{value * 100:.0f}%"
    elif 1 <= value <= 100:
        return f"{value:.0f}%"
    else:
        raise ValueError(f"Invalid value: {value}")



