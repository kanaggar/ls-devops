import logging
import sys
from awsglue.utils import getResolvedOptions
import utility_modules
from csv import QUOTE_ALL
import numpy as np
from os import path
import pandas as pd
from datetime import date
from datetime import date, datetime
import CommonUtilities_canada
import UtilityConstants_canada as Const
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
v_config_key=args['config_key']
logger = logging.getLogger()
logger.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


def master_orchestrator(v_config_key):

    v_env = args['ENV'].lower().strip()
    logger.info("Environment = {v_env}".format(v_env=v_env))
    job_id = args['JOB_NAME']
    logger.info("JOB_ID={job_id}".format(job_id=job_id))
    current_ts = datetime.now()
    AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)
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
    v_base_s3_output_path_updated = v_base_s3_output_path.split("s3://")[1]
    v_process = config_record["RDS_pickup_location"]
    v_wf_name = config_record["wf_name"].format(ENV=ENV)
    file_extension=config_record["file_extension"]
    extension_check_flg=config_record["extension_check_flg"]
    fie_staging_path=config_record["output_folder"]
    file_delimiter=str(config_record["File_Delimiter"])
    file_column_cnt=config_record["Column_Count"]
    skip_rows=int(config_record["skip_rows"])
    column_check_flg=config_record["column_check_flg"]
    actv_flg=config_record["is_active"]
    per_cols = str(config_record["Name_Percentage_fields"])
    dt_cols = str(config_record["Name_Date_Fields"])
    dt_format = str(config_record["Date_Fields_Format"])
    frmt_int=str(config_record["Format_To_Int"])
    frmt_float = str(config_record["Format_To_Float"])
    set_decimal_place=str(config_record["Set_Decimal_Place_For_Float_Type"])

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
        latest_record = records[0] # by default 1st record
        if fetched_records_count > 1:
            latest_record = max(records, key=lambda x: x['src_create_date'])

        logger.info("{app_name}: Job will continue for record {record}: ".format(app_name=app_name, record=latest_record))
        raw_folder_name=latest_record['raw_folder_name']
        raw_file_name=latest_record['raw_file_name']
        print(raw_file_name)
        print(raw_folder_name)
        raw_bucket_name = raw_folder_name.split("s3://")[1].split("/")[0]
        file_key = raw_folder_name.split("s3://")[1].split(raw_bucket_name + "/")[1]+raw_file_name
        print(file_key)
        #for file_attribute in file_attribute_list:
        # Extracting file Attribute of each file
        # messages variable
        delete_message = "File successfully deleted from the bronze S3 "
        delete_fail_message = "File Could not be deleted from bronze S3 "
        excel_to_csv = "Converting xls to csv "
        excel_to_csv_success = "File converted to csv "
        excel_to_csv_fail = "File conversion to csv failed: "
        column_validation_success = "Number of columns matched for file: "
        column_validation_fail = "Number of column mismatched: "
        stage_move_success = "File Moved to Silver S3 folder successfully"
        stage_move_fail = "File Could not be moved to Silver S3 folder : "
        logging.info("File Delimiter of file is: " + str(file_delimiter))

        # Checking File Extension of a file
        
        if actv_flg.lower() == 'y':
            try:    
                if extension_check_flg.lower() == 'y':
                    # coding=utf8
                    #logging.info("Checking file extension of file" + file_key)
                    result_extension_check = CommonUtilities_canada.check_file_extension(file_key,
                                                                                  raw_bucket_name,
                                                                                  file_extension)
                    print(result_extension_check)
                    if result_extension_check[Const.STATUS_KEY] == "success":
                        logging.info("File Extension Matched for File: " + file_key)
                    else:
                        log_msg = "File extension not matched"
                        print(log_msg)
                        logging.info(log_msg + file_key)
                        v_error= "File extension not matched for File"
                        raise Exception(v_error)
                # Converting excel to csv
                if file_extension.lower() in ('xls', 'xlsx','xlsm','xlsb'):
                    # coding=utf8
                    logging.info(excel_to_csv + file_key)
                    result_csv_conversion = CommonUtilities_canada.excel_to_csv(file_key,raw_bucket_name, skip_rows, file_delimiter, per_cols, dt_cols, dt_format,frmt_int,frmt_float,set_decimal_place)
                    if result_csv_conversion[Const.STATUS_KEY] == 'success':
                        logging.info(excel_to_csv_success + file_key)
                    else:
                        logging.error(excel_to_csv_fail + file_key)
                        v_error= "Error while File conversion to csv for file"
                        raise Exception(v_error)
                    # Changing the file_key from .xls or .xlsx to .csv for further processing
                    # coding=utf8
                    file_key = path.splitext(file_key)[0] + str('.csv')
                # Checking Number of columns in the file
                if column_check_flg.lower() == 'y' and file_extension.lower() != 'zip':
                    result_column_check = CommonUtilities_canada.check_number_of_columns(file_key,
                                                                                  raw_bucket_name,
                                                                                  file_delimiter, file_column_cnt,skip_rows)
                    if result_column_check[Const.STATUS_KEY] == 'success':
                        logging.info(column_validation_success + file_key)
                    else:
                        logging.error(column_validation_fail + file_key)
                        v_error= "Number of column mismatched for file"
                        raise Exception(v_error)
                    result_move_stage, final_path, file_name = CommonUtilities_canada.file_copy_utility(file_key,raw_bucket_name, v_base_s3_output_path_updated,
                                                                          fie_staging_path)
                    if result_move_stage[Const.STATUS_KEY] == "success":
                        print(stage_move_success)
                    else:
                        logging.error(stage_move_fail + file_key)
                        v_error= "Error as File Could not be moved to Silver S3 folder"
                        raise Exception(v_error)  
                    if file_extension.lower() not in ('txt','csv'):
                        result_delete = CommonUtilities_canada.delete_file(file_key, raw_bucket_name)
                        if result_delete[Const.STATUS_KEY] == "success":
                            logging.info(delete_message + file_key)
                        else:
                            logging.error(delete_fail_message + file_key)
                            v_error="Error while deleting the file from Bronze S3"
                            raise Exception(v_error) 
            except Exception as e:
                v_error = str(e)
                file_name = ""
                file_key=""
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

            if column_check_flg.lower() == 'y' and file_extension.lower() != 'zip':
                record = latest_record
                v_key_val = record["ID-Key"]
                v_raw_ingest_start_time = record["raw_ingest_start_time"]
                update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                                    'raw_folder_name': record['raw_folder_name'],
                                    'glue_process_job_id': job_id, 'glue_process_job_run_id': job_run_id,
                                    'process_folder_name': v_base_s3_output_path +"/"+ final_path, 'process_error': v_error_short,
                                    'process_file_name': file_name,
                                    'process_data_count': 'NA', 'process_start_time': v_process_start_time}
                response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
                logger.info("{app_name}: process_log_updation response_code={response_code} & attribute_changed_value={attribute_changed_value}".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))

            if v_error != "":
                utility_modules.message_content(process_update_items, v_error, v_layer_type, v_env)
                raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name, v_error=v_error))              
        
        # processing zipped files
        if actv_flg.lower() == 'y' and file_extension.lower() == 'zip':
            try:
                logging.info("Unzipping the files: " + file_key)
                result_unzip = CommonUtilities_canada.unzip_file_utility(file_key, raw_bucket_name)
                if result_unzip[Const.STATUS_KEY] == "success":
                    logging.info("File successfully unzipped: " + file_key)
                    logging.info("Checking the unzipped file extension:")
                    for unzipped_file in result_unzip[Const.RESULT_KEY]:
                        final_key = unzipped_file.split('/')[-1]
                        if path.splitext(final_key)[1].lower() in ('.xls', '.xlsx','.xlsm','.xlsb'):
                            logging.info(excel_to_csv + unzipped_file)
                            result_csv_conversion = CommonUtilities_canada.excel_to_csv(unzipped_file,raw_bucket_name,
                                                                                  skip_rows, file_delimiter, per_cols, dt_cols, dt_format,frmt_int,frmt_float,set_decimal_place)
                            if result_csv_conversion[Const.STATUS_KEY] == 'success':
                                logging.info(excel_to_csv_success + unzipped_file)
                            else:
                                logging.error(excel_to_csv_fail + unzipped_file)
                                v_error= "Error while File conversion to csv for file" 
                                raise Exception(v_error)
                            # Changing the file_key from .xls or .xlsx to .csv for further processing
                            unzipped_file = path.splitext(unzipped_file)[0] + str('.csv')
                            # Checking Number of columns in the file
                        if column_check_flg.lower() == 'y':
                            result_column_check = CommonUtilities_canada.check_number_of_columns(unzipped_file,
                                                                                          raw_bucket_name,
                                                                                          file_delimiter,
                                                                                          file_column_cnt,skip_rows
                                                                                          )
                            if result_column_check[Const.STATUS_KEY] == 'success':
                                logging.info(column_validation_success + unzipped_file)
                            else:
                                logging.error(
                                    column_validation_fail + unzipped_file)
                                v_error= "Number of column mismatched for file" 
                                raise Exception(v_error) 
                        result_move_stage , final_path, file_name  = CommonUtilities_canada.file_copy_utility(unzipped_file,
                                                                              raw_bucket_name, v_base_s3_output_path_updated,
                                                                              fie_staging_path)
                        if result_move_stage[Const.STATUS_KEY] == "success":
                            print(stage_move_success)
                        else:
                            logging.error(stage_move_fail + unzipped_file)
                            v_error= "Error as File Could not be moved to Silver S3 folder"
                            raise Exception(v_error) 
                        if path.splitext(final_key)[1].lower() not in ('.txt','.csv'):
                            result_delete = CommonUtilities_canada.delete_file(unzipped_file, raw_bucket_name)
                            if result_delete[Const.STATUS_KEY] == "success":
                                logging.info(delete_message + unzipped_file)
                            else:
                                logging.error(delete_fail_message + unzipped_file)
                                v_error="Error while deleting the file from Bronze S3"
                                raise Exception(v_error) 
            except Exception as e:
                v_error = str(e)
                file_name = ""
                final_path=""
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

            record = latest_record
            v_key_val = record["ID-Key"]
            v_raw_ingest_start_time = record["raw_ingest_start_time"]
            update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                                    'raw_folder_name': record['raw_folder_name'],
                                    'glue_process_job_id': job_id, 'glue_process_job_run_id': job_run_id,
                                    'process_folder_name': v_base_s3_output_path +"/"+ final_path, 'process_error': v_error_short,
                                    'process_file_name': file_name,
                                    'process_data_count': 'NA', 'process_start_time': v_process_start_time}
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
    
    