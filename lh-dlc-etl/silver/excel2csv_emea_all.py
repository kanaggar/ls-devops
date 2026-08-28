####################################
# Convert Excel sheet docs to CSV
####################################

import logging
import sys

from awsglue.utils import getResolvedOptions

import datetime
import csv
import pandas as pd
import utility_modules
from csv import QUOTE_ALL
import ast
import numpy as np
from sys import argv
from os import listdir, remove
from os.path import join
from shutil import rmtree
from datetime import date,timedelta
from argparse import ArgumentParser, RawTextHelpFormatter
from configparser import ConfigParser
from pandas import read_excel,to_numeric
from boto3 import resource, client
from re import findall
import warnings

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

def extract_before_so(filename):
  import re
  pattern = r"(?:^|_)([A-Z]{2})(?=_SO)"
  match = re.search(pattern, filename)

  return match.group(1) if match else None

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
    #v_c_flag=config_record['c_flag']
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
    #v_cols = ast.literal_eval(config_record["cols"])
    skip_rows=int(config_record["skip_rows"])
    v_col = config_record["col"]
    v_columns = list(v_col.split(','))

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
            file_to_read = get_file_to_read(app_name, latest_record)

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

                    df_to_write = get_output_df(file_to_read,skip_rows)
                    if df_to_write is not None:
                        
                        v_output_file = v_output_path + v_output_file_name
                        final_df_row_count = df_to_write.shape[0]   

                        if 'BE_UNIVERSE_PHARMACY' in file_to_read.upper():
                        # Clean the dataframe's column names
                            df = read_excel(file_to_read,sheet_name = 'TARGET PHARMACIES v02')
                            df.columns = df.columns.str.lower()
                            df.columns = df.columns.str.replace(' ', '_')
                            df.columns = df.columns.str.replace('[^a-zA-Z0-9_]', '')
                            df.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)#line_terminator='\r\n')
                            logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                            process_update_items['process_file_name'] = v_output_file_name


                        elif 'RU_TERR_MAP' in file_to_read.upper():
                        # Clean the dataframe's column names
                            df = read_excel(file_to_read)
                            df.columns = df.columns.str.replace('[^a-zA-Z0-9_]', '')
                            #Removing Unnecessary data from 1st column
                            df.iloc[:, 0] = df.iloc[:, 0].apply(to_numeric, errors='coerce')
                            df = df[df.iloc[:, 0].notna()]
                            df.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)#line_terminator='\r\n')
                            logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                            process_update_items['process_file_name'] = v_output_file_name
                        
                        elif 'UK_SALES_MAPPING' in file_to_read.upper():
                        # Clean the dataframe's column names
                            df = read_excel(file_to_read,header=4).iloc[:,1:]
                            df.columns = df.columns.str.replace('[^a-zA-Z0-9_]', '')
                            df.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)#line_terminator='\r\n')
                            logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                            process_update_items['process_file_name'] = v_output_file_name

                        elif 'IE_SALES_MAPPING' in file_to_read.upper():
                        # Clean the dataframe's column names
                            #print('file_to_read:',file_to_read)
                            df = read_excel(file_to_read,header=4).iloc[:,:5]
                            df.columns = df.columns.str.replace('[^a-zA-Z0-9_]', '')
                            df.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)#line_terminator='\r\n')
                            logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                            process_update_items['process_file_name'] = v_output_file_name

                        elif 'PT_INSIDE_SALES' in file_to_read.upper():
                        # Clean the dataframe's column names
                            #print('file_to_read:',file_to_read)
                            df = read_excel(file_to_read,header=5)
                            df.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)#line_terminator='\r\n')
                            logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                            process_update_items['process_file_name'] = v_output_file_name

                        elif 'SP_INSIDE_SALES_MAP' in file_to_read.upper():
                        # Clean the dataframe's column names
                            #print('file_to_read:',file_to_read)
                            df = read_excel(file_to_read)
                            df.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)#line_terminator='\r\n')
                            logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                            process_update_items['process_file_name'] = v_output_file_name

                        elif 'SP_INSIDE_SALES' in file_to_read.upper():
                        # Clean the dataframe's column names
                            #print('file_to_read:',file_to_read)
                            df = read_excel(file_to_read,header=5)
                            df.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)#line_terminator='\r\n')
                            logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                            process_update_items['process_file_name'] = v_output_file_name

                        elif 'UK MINI-BRICKS NEW' in file_to_read.upper():
                        # Clean the dataframe's column names
                            # Extract Date Logic
                            df_initial = read_excel(file_to_read, header=2)
                            date_filter = ''.join(findall(r'\d+', df_initial.columns[3]))
                            Date = date_filter[2:] + '-' + date_filter[:2] + '-01'

                            # Read and clean the data
                            df = read_excel(file_to_read, header=3).iloc[:, :-1]
                            v_columns.append(Date)
                            df.columns = v_columns

                            # Data Cleaning
                            df.replace('-', np.nan, inplace=True)
                            df = df[df['territory'] != ' Grand Total']
                            df = df[~df["client_line"].astype(str).str.contains('Subtotal')]

                            # Adding Month Column
                            df['month'] = Date
                            df.insert(0, 'month', df.pop('month'))
                            df.rename({Date: 'total'}, axis=1, inplace=True)

                            df.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)#line_terminator='\r\n')
                            logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                            process_update_items['process_file_name'] = v_output_file_name

                        else:
                        # Clean the dataframe's column names
                            df = read_excel(file_to_read)
                            df.columns = df.columns.str.lower()
                            df.columns = df.columns.str.replace(' ', '_')
                            df.columns = df.columns.str.replace('[^a-zA-Z0-9_]', '')
                            df.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)#line_terminator='\r\n')
                            logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                            process_update_items['process_file_name'] = v_output_file_name

                        #df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL)#line_terminator='\r\n')
                        #logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                        #process_update_items['process_file_name'] = v_output_file_name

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

    return file_to_read


def get_output_df(file_to_read,skip_rows):
    logger.info(f"get_output_df: Reading file input ${file_to_read}")
    df = pd.read_excel(file_to_read,skiprows=skip_rows)
    return df

