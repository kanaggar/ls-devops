import logging
import sys

from awsglue.utils import getResolvedOptions
import pandas as pd
import ftplib
import json
import math
import os
import utility_modules
from csv import QUOTE_ALL
from os import listdir, remove
from os.path import join
import io
import boto3
from io import BytesIO
from csv import QUOTE_ALL
from sys import argv
from configparser import ConfigParser
from os import listdir, remove
from os.path import join
from shutil import rmtree
# import datetime
from datetime import datetime, date, timedelta
from argparse import ArgumentParser, RawTextHelpFormatter
import numpy as np
from pandas import read_excel, Series, concat, date_range, offsets, to_numeric
from boto3 import resource, client
import warnings

warnings.filterwarnings('ignore')
from pandas import read_excel

logger = logging.getLogger()
logger.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME','config_key','src_config_key'])
v_env = args['ENV']
v_config_key=args['config_key']
v_config_key_src = args['src_config_key']
print("config_key_src=", v_config_key_src)


logger.info("Start fetching the details for raw_file coming from citrix")
AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)
response = utility_modules.scan_dynamo_config_by_key(v_config_key_src)
response_code = response['ResponseMetadata']['HTTPStatusCode']
if response_code != 200:
    raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))

config_records_src = response['Items']
if len(config_records_src) != 1:
    raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records_src))

config_record_src = config_records_src[0]
v_data_source_src = config_record_src["source"]
app_name_src=config_record_src["app_name"]
v_ingestion_subject_src = config_record_src["ingestion_subject"]
v_process_src = config_record_src["raw_pickup_location"]
v_key_val_pattern_src = "{}-{}-".format(v_data_source_src, v_ingestion_subject_src)
print(v_key_val_pattern_src)
logger.info("{app_name_src}: Successfully fetched the details for raw_file coming from citrix".format(app_name_src=app_name_src))

def convert(columns, output_file, v_config_key,ingestion_subject):
    start_timestamp = datetime.today().strftime("%Y-%m-%d-%H:%M:%S")
    v_env = args['ENV']
    s3 = boto3.client('s3')
    v_end_zone = 'na'
    output_data_count = 0
    v_key_val, v_raw_ingest_start_time, v_zone, app_name = "NA", "NA", "NA", "NA"
    v_error = ""
    v_raw_folder_name = ""
    v_layer_type = "DB_RAW"
    raw_update_items = {'id_key': v_config_key, 'glue_ingest_job_id': 'NA', 'glue_ingest_job_run_id': 'NA',
                        'app_name': 'NA',
                        'glue_wf_name': 'NA', 'raw_ingestion_output_path': 'NA', 'incremental_fetch_expr': 'NA',
                        'current_query_being_run': 'NA'}
    ############################################################################################################################################
    try:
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
        v_data_source = config_record["source"]
        v_ingestion_subject = ingestion_subject
        print("ingestion_subject",ingestion_subject)
        v_zone = config_record["processing_zone"]
        v_raw_s3_path = config_record["raw_s3_path"]
        output_path = config_record["raw_s3_path"] + "/" + config_record['raw_file_name']
        v_raw_s3_bucket_name = config_record["raw_s3_bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                                          AWS_REGION_NAME=AWS_REGION_NAME)

        v_s3_path = config_record["s3_path"]
        v_file_name = config_record["raw_file_name"]

        try:
            v_glue_wf_name = config_record['glue_wf_name'].format(ENV=ENV)
        except Exception:
            v_glue_wf_name = "NA"

        raw_update_items['app_name'] = app_name
        raw_update_items['glue_wf_name'] = v_glue_wf_name
        
        v_starting_zone = v_zone
        if v_starting_zone.lower() == 'raw_start':
            v_end_zone = 'raw_end'
        else:
            v_end_zone = v_zone

        logger.info("{app_name}: Master Job starting..for config-Key: {v_config_key} ".format(app_name=app_name,
                                                                                              v_config_key=v_config_key))

        ############################################### PRE-PROCESS LOGGING ACTIVITY STARTS #######################################################

        job_id = args['JOB_NAME']
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
        job_run_id = utility_modules.get_glue_job_run_id(job_id)
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))

        raw_update_items['glue_ingest_job_id'] = job_id
        raw_update_items['glue_ingest_job_run_id'] = job_run_id

        current_ts = datetime.now()
        v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day
        current_ts_formatted = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        logger.info("current_ts_formatted:{}".format(current_ts_formatted))
        current_ts_formatted2 = str(current_ts.strftime('%Y%m%d%H%M%S'))
        logger.info("current_ts_formatted2:{}".format(current_ts_formatted2))
        logger.info(
            "{app_name}: v_year,v_month,v_day are [{v_year},{v_month},{v_day}]".format(app_name=app_name,
                                                                                      v_year=v_year,
                                                                                      v_month=v_month,
                                                                                      v_day=v_day))
        response_code, records = utility_modules.scan_process_log(v_key_val_pattern_src, v_process_src)
        latest_record = records[0]
        v_src_file_name = latest_record['raw_file_name']
        v_src_folder_name = latest_record['raw_folder_name']
        v_raw_file_path=config_record['citrix_source_location']
        v_folder_name=config_record['folder_name']
        print("Folder_Name:",v_folder_name)
        ######################################################################################################
        v_key_val = "{}-{}-{}".format(v_data_source, v_ingestion_subject, current_ts_formatted2)
        logger.info("{app_name}: v_key_val=[{v_key_val}]".format(app_name=app_name, v_key_val=v_key_val))

        params_dict = {'data_source': v_data_source, 'ingestion_subject': v_ingestion_subject, 'job_id': job_id,
                      'job_run_id': job_run_id,'src_file_name':output_file,'src_file_path':v_raw_file_path}

        metadata_initial_insert_dict_formed, v_key_val, v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(
            params_dict)
        logger.info(
            "{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(
                app_name=app_name, metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))

        response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
        logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,
                                                                                              response_code=response_code))

        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
        v_target_s3_path = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
        logger.info(
            "{app_name}: Partition value:{v_target_s3_path}".format(app_name=app_name,
                                                                    v_target_s3_path=v_target_s3_path))

        v_final_s3_path = "{}{}".format(v_s3_path, v_target_s3_path)
        logger.info(
            "{app_name}: Final S3 output path:{v_final_s3_path}".format(app_name=app_name,
                                                                        v_final_s3_path=v_final_s3_path))

        v_raw_folder_name = "s3://{}/{}{}".format(v_raw_s3_bucket_name, v_final_s3_path,v_folder_name)
        logger.info("{app_name}: Raw S3 output folder name:{v_raw_folder_name}".format(app_name=app_name,
                                                                                      v_raw_folder_name=v_raw_folder_name))

        logger.info("{app_name}: Starting Source data Fetch".format(app_name=app_name))

        try:
            logger.info("{app_name}: Starting S3 data Fetch".format(app_name=app_name))
            v_src_file_path=os.path.join(*v_src_folder_name.split('/')[3:])+v_src_file_name
            logger.info("{app_name}: Fetched Folder name from Process Log".format(app_name=app_name))
            
            obj = s3.get_object(Bucket=v_raw_s3_bucket_name, Key=v_src_file_path)
            data = obj['Body'].read()
            df = pd.read_excel(io.BytesIO(data), skiprows=3)
            logger.info("{app_name}: File read successfully".format(app_name=app_name))
            c = [str(x) for x in df.columns]
            c = [i.split(".")[0] if "." in i else i for i in c]
            c = [int(num) if num.isdigit() else num for num in c]
            new_c = []
            for value in c:
                if isinstance(value, str):
                    try:
                        date_obj = datetime.strptime(value, '%Y-%m-%d %H:%M:%S')
                        month = date_obj.strftime('%b').upper()
                        new_c.append(month)
                    except ValueError:
                        new_c.append(value)
                else:
                    new_c.append(value)

            new_c[25:37] = ['NTS_TGT_' + x for x in new_c[25:37]]
            new_c[37:49] = ['NTS_ACT_' + x for x in new_c[37:49]]
            new_c[49:61] = ['SO_TGT_CY_' + x for x in new_c[49:61]]
            new_c[61:73] = ['SO_ACT_CY_' + x for x in new_c[61:73]]
            new_c[73:85] = ['MTR_OTVERIO_ACT_' + x for x in new_c[73:85]]
            new_c[85:97] = ['MTR_VERIOVUE_ACT_' + x for x in new_c[85:97]]
            new_c[97:109] = ['SO_ACT_PY_' + x for x in new_c[97:109]]
            df.columns = new_c

            df.drop(df.columns[2], axis=1, inplace=True)
            df = df.loc[:, ~df.columns.str.contains('Unname')]
            df.replace('-', 0, inplace=True)
            df = df.applymap(lambda x: 0 if isinstance(x, str) and x.lower() == 'vacancy' else x)
            # Filtering Columns
            df = df.iloc[:, columns]
            v_folder_name=config_record['folder_name']
            v_output_path = v_s3_path + v_target_s3_path+v_folder_name+output_file
            df.to_csv("s3://" + v_raw_s3_bucket_name + "/" + v_output_path, encoding='utf-8-sig', index=False,sep='|')
            logger.info("{app_name}: {output_file} successfully created at s3 location s3://  {v_raw_s3_bucket_name}  /  {v_output_path}".format(app_name=app_name,output_file=output_file,v_raw_s3_bucket_name=v_raw_s3_bucket_name,v_output_path=v_output_path))
            
        except Exception as e:
            v_error = str(e)
            logger.error(
                "{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name, v_error=v_error))

                ######################################################################################################
    except Exception as e:
        v_error = str(e)
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name, v_error=v_error))

    ############################################### POST-PROCESS LOGGING ACTIVITY STARTS #######################################################
    if len(v_error) > 500:
        output_data_count = 0
        try:
            v_error_short = v_error.split("Caused by:")[1].split("at ")[0]
        except Exception as e1:
            logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name, e=e1))
            try:
                v_error_short = v_error.split("Trace:")[1].split("Exception:")[1]
            except Exception as e2:
                logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name, e=e1))
                v_error_short = v_error[:500]
    else:
        v_error_short = v_error
        
    v_is_raw_ingested='Yes'

    update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                        'raw_folder_name': v_raw_folder_name, 'raw_file_name': output_file,
                        'raw_ingest_errors': v_error_short,'is_raw_ingested':v_is_raw_ingested}
    response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
    logger.info(
        "{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(
            app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))

    if v_error != "":
        utility_modules.message_content(raw_update_items, v_error, v_layer_type, v_env)
        raise RuntimeError(
            "{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(
                app_name=app_name,
                v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,
                                                                                        v_config_key=v_config_key))


convert(range(0, 20), "ACTIVE_REP_FILE.csv", v_config_key,"china_final_gt_active_rep_file")
convert([0, 1, 15, 16, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33], "NTS_TARGETS.csv", v_config_key,"china_final_gt_nts_targets")
convert([0, 1, 15, 16, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45], "NTS_ACTUALS.csv", v_config_key,"china_final_gt_nts_actuals")
convert([0, 1, 15, 16, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57], "STRIP_SO_TGT.csv", v_config_key,"china_final_gt_strip_so_tgt")
convert(
    [0, 1, 15, 16, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103,
     104, 105], "STRIP_SO_ACTL.csv", v_config_key, "china_final_gt_strip_so_actl")
convert([0, 1, 15, 16, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80,
         81], "MTR_OTVERIO_ACT.csv", v_config_key,"china_final_gt_mtr_otverio_act")
convert([0, 1, 15, 16, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93], "MTR_VERIOVUE_ACT.csv",
        v_config_key,"china_final_gt_mtr_veriovue_act")
print('Execution Completed')