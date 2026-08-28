import boto3
import pandas as pd
import utility_modules
import sys
from awsglue.utils import getResolvedOptions
import datetime
import logging
import zipfile
import os
import shutil


def get_dynamodb_config(v_config_key):
    logger.info("{app_name}: start get_dynamodb_config function".format(app_name=glue_job_name))
    aws_account_id, aws_region_name, v_env, v_app = utility_modules.get_aws_paramteres()
    # Scan DynamoDb by Id_Key attribute
    response = utility_modules.scan_dynamo_config_by_key(v_config_key)
    response_code = response['ResponseMetadata']['HTTPStatusCode']
    if response_code != 200:
        raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))

    config_records = response['Items']
    if len(config_records) != 1:
        raise ValueError(
            "scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records, config_records={}".format(
                config_records))
    config_record = config_records[0]

    config_dict = {
        "id_key": config_record['ID-Key'],
        "base_s3_output_path": config_record['base_s3_output_path'].format(APP=v_app,
                                                                           AWS_REGION_NAME=aws_region_name,
                                                                           AWS_ACCOUNT_ID=aws_account_id,
                                                                           V_ENV=v_env),
        "filename": config_record['filename'],
        "file_type": config_record['file_type'],
        "ingestion_subject": config_record["ingestion_subject"],
        "isactive": config_record['isactive'],
        "source": config_record['source'],
        "validate_s3_output_bucket": config_record['validate_s3_output_bucket'].format(APP=v_app,
                                                                                       AWS_REGION_NAME=aws_region_name,
                                                                                       AWS_ACCOUNT_ID=aws_account_id,
                                                                                       V_ENV=v_env),
        'expected_file_size_deviation': int(config_record['expected_file_size_deviation']),
        'expected_row_count_deviation': int(config_record['expected_row_count_deviation']),
        'new_file_sheet_name': config_record['new_file_sheet_name'],
        'comparison_file_sheet_name': config_record['comparison_file_sheet_name']

    }
    logger.info("{app_name}: exit get_dynamodb_config function".format(app_name=glue_job_name))
    return config_dict


def get_log_record(config_dict):
    logger.info("{app_name}: start get_log_record function".format(app_name=glue_job_name))
    v_key_val_pattern = "{}-{}-".format(config_dict['source'], config_dict['ingestion_subject'])
    print("v_key_val_pattern=", v_key_val_pattern)
    logger.info("{app_name}: v_key_val_pattern=".format(app_name=glue_job_name), v_key_val_pattern)

    response_code, log_record = utility_modules.scan_process_log(v_key_val_pattern, 'sf_automation_validation')

    if len(log_record) == 0:
        raise ValueError(
            "utility_modules method scan_process_log has fetched Zero records from execution log table")
    logger.info("{app_name}: exit get_log_record function".format(app_name=glue_job_name))
    return log_record


def get_s3_latest_file(raw_data_s3_location):
    logger.info("{app_name}: start get_s3_latest_file function".format(app_name=glue_job_name))
    raw_bucket_name = raw_data_s3_location.split("s3://")[1].split("/")[0]
    s3_prefix = raw_data_s3_location.split("s3://")[1].split(raw_bucket_name + "/")[1]

    response = s3.list_objects_v2(Bucket=raw_bucket_name, Prefix=s3_prefix)
    # print("response=",response)
    response_code = response['ResponseMetadata']['HTTPStatusCode']
    print("response_code:", response_code)
    if response_code != 200:
        raise RuntimeError("get_s3_latest_file: ERROR in s3 list objects, as response_code is not Equal to 200")

    contents = response['Contents']
    latest = max(contents, key=lambda x: x['LastModified'])
    latest_file_path = "s3://" + raw_bucket_name + "/" + latest['Key']
    if ('.xls' in latest_file_path) | ('.xlsx' in latest_file_path):
        s3_latest_file_path = latest_file_path
    else:
        s3_latest_file_path = ''


    logger.info("{app_name}: exit get_s3_latest_file function".format(app_name=glue_job_name))
    return s3_latest_file_path


def get_s3_file_size(bucket_name, file_key):
    logger.info("{app_name}: start get_s3_file_size function".format(app_name=glue_job_name))
    response = s3.head_object(Bucket=bucket_name, Key=file_key)

    response_code = response['ResponseMetadata']['HTTPStatusCode']
    if response_code != 200:
        raise RuntimeError("get_s3_file_size: ERROR in getting file size from S3 bucket, as response_code is not Equal to 200 ")

    s3_file_size = response['ContentLength']
    s3_file_size_mb = round(int(s3_file_size) / 1048576, 1)
    logger.info("{app_name}: exit get_s3_file_size function".format(app_name=glue_job_name))
    return s3_file_size_mb


def get_size_validation(old_file_size, new_file_size, size_deviation, old_file_path, new_file_path):
    logger.info("{app_name}: start get_size_validation function".format(app_name=glue_job_name))
    old_file_size_plus = old_file_size + (old_file_size * size_deviation / 100)
    old_file_size_minus = old_file_size - (old_file_size * size_deviation / 100)

    if old_file_size_plus >= new_file_size >= old_file_size_minus:
        size_validation = 'passed'
        logger.info("{app_name}: Validation for size check is - PASSED. New File size = {NEW_FILE_SIZE} | Comparison File Size = "
                    "{OLD_FILE_SIZE} | Expected Size Deviation Percentage = {SIZE_DEVIATION} | "
                    "Comparison File Size Plus Expected Deviation = {OLD_FILE_SIZE_PLUS} | File Size Minus "
                    "Expected Deviation = {OLD_FILE_SIZE_MINUS}".format(app_name=glue_job_name, NEW_FILE_SIZE=new_file_size,
                                                                        OLD_FILE_SIZE=old_file_size,
                                                                        SIZE_DEVIATION=size_deviation, OLD_FILE_SIZE_PLUS=old_file_size_plus,
                                                                        OLD_FILE_SIZE_MINUS=old_file_size_minus))
    else:
        size_validation = 'failed'

        logger.info("{app_name}: Validation for size check is - FAILED. Current File size = {NEW_FILE_SIZE} | Comparison File Size = "
                    "{OLD_FILE_SIZE} | Expected Size Deviation Percentage = {SIZE_DEVIATION} | "
                    "Comparison File Size Plus Expected Deviation = {OLD_FILE_SIZE_PLUS} | Comparison File Size Minus "
                    "Expected Deviation = {OLD_FILE_SIZE_MINUS}".format(app_name=glue_job_name, NEW_FILE_SIZE=new_file_size,
                                                                        OLD_FILE_SIZE=old_file_size,
                                                                        SIZE_DEVIATION=size_deviation, OLD_FILE_SIZE_PLUS=old_file_size_plus,
                                                                        OLD_FILE_SIZE_MINUS=old_file_size_minus))

        raise Exception("{app_name}: Validation for size check is - FAILED. New file path = {NEW_FILE_PATH} | Comparison File PATH = "
                        "{COMPARISON_FILE_PATH} |  New File size = {NEW_FILE_SIZE} |  "
                        "Comparison File Size = {OLD_FILE_SIZE} | Expected Size Deviation Percentage = {SIZE_DEVIATION} | "
                        "Comparison File Size Plus Expected Deviation = {OLD_FILE_SIZE_PLUS} | Comparison File Size Minus "
                        "Expected Deviation = {OLD_FILE_SIZE_MINUS}".format(app_name=glue_job_name, NEW_FILE_PATH=new_file_path,
                                                                            COMPARISON_FILE_PATH=old_file_path,
                                                                            NEW_FILE_SIZE=new_file_size,
                                                                            OLD_FILE_SIZE=old_file_size,
                                                                            SIZE_DEVIATION=size_deviation, OLD_FILE_SIZE_PLUS=old_file_size_plus,
                                                                            OLD_FILE_SIZE_MINUS=old_file_size_minus))
    logger.info("{app_name}: exit get_size_validation function".format(app_name=glue_job_name))


def get_dataframe_row_count(file, sheet_name):
    logger.info("{app_name}: start get_dataframe_row_count function".format(app_name=glue_job_name))
    logger.info("{app_name}: s3 file name = {FN} & sheet name = {SN}".format(app_name=glue_job_name, FN=file, SN=sheet_name))

    if file.endswith('xlsx'):
        current_directory = '/.pyenv/versions/python39_loaded/lib/python3.9/site-packages/'
        # Use shutil.rmtree() to remove a folder and its contents recursively
        shutil.rmtree('/.pyenv/versions/python39_loaded/lib/python3.9/site-packages/openpyxl/')
        root_path = '/tmp/'
        keyword = 'glue-python-libs-'
        final_folder = "{}/{}/".format(root_path, [folder for folder in os.listdir(root_path) if keyword in folder][0])
        print("final_folder:", final_folder)
        # Path to the custom module zip file within your Glue job directory
        zip_file_path = final_folder + 'openpyxl.zip'
        # Extract the contents of the zip file to a temporary directory
        temp_extract_path = '/.pyenv/versions/python39_loaded/lib/python3.9/site-packages/'  # '/tmp/custom_module_extracted/'
        with zipfile.ZipFile(zip_file_path, 'r') as zip_ref:
            zip_ref.extractall(temp_extract_path)

        report_df = pd.read_excel(file, sheet_name=sheet_name, na_filter=False, engine='openpyxl')

    elif file.endswith('xls'):
        report_df = pd.read_excel(file, sheet_name=sheet_name, na_filter=False)

    logger.info("{app_name}: report_df created".format(app_name=glue_job_name))
    report_df.drop(index=report_df.index[:8], axis=0, inplace=True)  # drop first 9 rows
    report_df.drop(report_df.tail(6).index, inplace=True)  # drop last 6 rows
    # make 1st row as header
    header_row = report_df.iloc[0]
    report_df = pd.DataFrame(report_df.values[1:], columns=header_row)
    logger.info("{app_name}: exit get_dataframe_row_count function".format(app_name=glue_job_name))
    return report_df.shape[0]


def get_row_count_validation(old_file_row_count, new_file_row_count, row_count_deviation, old_file_path, new_file_path):
    logger.info("{app_name}: start get_row_count_validation function".format(app_name=glue_job_name))
    old_file_row_count_plus = old_file_row_count + (old_file_row_count * row_count_deviation / 100)
    old_file_row_count_minus = old_file_row_count - (old_file_row_count * row_count_deviation / 100)

    if old_file_row_count_plus >= new_file_row_count >= old_file_row_count_minus:
        row_count_validation = 'passed'
        logger.info("{app_name}: Validation for row count is - PASSED. New File Row Count = {NEW_FILE_RC} | Comparison File Row Count = "
                    "{OLD_FILE_RC} | Expected Row Count Deviation Percentage = {RC_DEVIATION} | "
                    "Comparison File Row Count Plus Expected Deviation = {OLD_FILE_RC_PLUS} | "
                    "Comparison File Row Count Minus Expected Deviation = {OLD_FILE_RC_MINUS}".format(app_name=glue_job_name,
                                                                                                      NEW_FILE_RC=new_file_row_count,
                                                                                                      OLD_FILE_RC=old_file_row_count,
                                                                                                      RC_DEVIATION=row_count_deviation,
                                                                                                      OLD_FILE_RC_PLUS=old_file_row_count_plus,
                                                                                                      OLD_FILE_RC_MINUS=old_file_row_count_minus))

    else:
        row_count_validation = 'failed'
        logger.info("{app_name}: Validation for row count is - FAILED. New File Row Count = {NEW_FILE_RC} | Comparison File Row Count = "
                    "{OLD_FILE_RC} | Expected Row Count Deviation Percentage = {RC_DEVIATION} | "
                    "Comparison File Row Count Plus Expected Deviation = {OLD_FILE_RC_PLUS} | "
                    "Comparison File Row Count Minus Expected Deviation = {OLD_FILE_RC_MINUS}".format(app_name=glue_job_name,
                                                                                                      NEW_FILE_RC=new_file_row_count,
                                                                                                      OLD_FILE_RC=old_file_row_count,
                                                                                                      RC_DEVIATION=row_count_deviation,
                                                                                                      OLD_FILE_RC_PLUS=old_file_row_count_plus,
                                                                                                      OLD_FILE_RC_MINUS=old_file_row_count_minus))

        raise Exception("{app_name}: Validation for row count is - FAILED. New File Row Count = {NEW_FILE_RC} | Comparison File Row Count = "
                        "{OLD_FILE_RC} | Expected Row Count Deviation Percentage = {RC_DEVIATION} | "
                        "Comparison File Row Count Plus Expected Deviation = {OLD_FILE_RC_PLUS} | "
                        "Comparison File Row Count Minus Expected Deviation = {OLD_FILE_RC_MINUS}".format(app_name=glue_job_name,
                                                                                                          NEW_FILE_RC=new_file_row_count,
                                                                                                          OLD_FILE_RC=old_file_row_count,
                                                                                                          RC_DEVIATION=row_count_deviation,
                                                                                                          OLD_FILE_RC_PLUS=old_file_row_count_plus,
                                                                                                          OLD_FILE_RC_MINUS=old_file_row_count_minus))

    logger.info("{app_name}: exit get_row_count_validation function".format(app_name=glue_job_name))


def copy_s3_file(config_dict, log_record):
    logger.info("start copy_s3_file function")
    input_bucket_name = log_record['src_file_path'].split('/', 3)[2]
    logger.info("input_bucket_name = ", input_bucket_name)
    input_file_key = log_record['src_file_path'].split('/', 3)[3] + '/' + log_record['src_file_name']
    logger.info("input_file_key = ", input_file_key)

    # For Partition
    v_year, v_month, v_day = datetime.datetime.today().strftime("%Y"), datetime.datetime.today().strftime("%m"), datetime.datetime.today(
    ).strftime("%d")

    v_target_s3_path = "{}/{}/year={}/month={}/day={}/{}".format(config_dict['source'], config_dict['ingestion_subject'],
                                                                 v_year, v_month, v_day,
                                                                 log_record['src_file_name']).split('.')[0] \
                       + '_' + str(datetime.datetime.now().strftime("%Y-%m-%d-%H:%M:%S")) \
                       + '.' + config_dict['file_type']
    logger.info("v_target_s3_path = ", v_target_s3_path)

    s3_output_path = "s3://" + str(config_dict['validate_s3_output_bucket']) + '/' + str(v_target_s3_path)
    logger.info("s3_output_path =", s3_output_path)

    response = s3.copy_object(
        Bucket=config_dict['validate_s3_output_bucket'],
        CopySource={'Bucket': input_bucket_name, 'Key': input_file_key},
        Key=v_target_s3_path
    )

    response_code = response['ResponseMetadata']['HTTPStatusCode']
    logger.info("response_code:", response_code)
    if response_code != 200:
        raise RuntimeError("copy_s3_file: ERROR in copying the file to output bucket, as response_code is not Equal to 200")

    logger.info("exit copy_s3_file function")
    return response, s3_output_path


if __name__ == '__main__':
    try:
        glue_start_time = str(datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))

        logger = logging.getLogger()
        logger.setLevel(logging.INFO)
        ##logging.DEBUG

        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(logging.INFO)
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.info("TESTING check..!!")

        # @params: [JOB_NAME]
        args = getResolvedOptions(sys.argv, ['JOB_NAME', 'config_key'])
        glue_job_name = args['JOB_NAME']
        v_config_key = args['config_key']
        portal_name = v_config_key.split('-')[0]
        glue_job_id = utility_modules.get_glue_job_run_id(glue_job_name)
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=glue_job_name, job_id=glue_job_id))

        s3 = boto3.client('s3')

        config_dict = get_dynamodb_config(v_config_key)
        logger.info("{app_name}: config_dict={CONFIG_DICT}".format(app_name=glue_job_name, CONFIG_DICT=config_dict))

        log_record = get_log_record(
            config_dict)  # "ID-Key, raw_ingest_start_time, web_column_count, web_records_count, web_file_size, src_file_path"

        logger.info("{app_name}: log_record={LOG_DICT}".format(app_name=glue_job_name, LOG_DICT=log_record))
        logger.info("{app_name}: length of log_record={LEN_LOG_DICT}".format(app_name=glue_job_name, LEN_LOG_DICT=len(log_record)))
        logger.info("{app_name}: config_dict & log_record created successfully".format(app_name=glue_job_name))

    except Exception as e:
        error_message = str(e)
        logger.error("{app_name}: EXCEPTION occurred - {EXP}".format(app_name=glue_job_name, EXP=error_message))
        # SNS NOTIFICATION
        sns_dict_failed = {
            'portal_name': portal_name,
            'glue_job_run_id': glue_job_id,
            'key_id': v_config_key,
            'glue_job_name': glue_job_name,
            'sns_error_msg': 'EXCEPTION occurred - {EXP}'.format(EXP=error_message)
        }
        utility_modules.glue_validation_sns_notification(sns_dict=sns_dict_failed, sns_status='failed')

        raise Exception("{app_name}: EXCEPTION occurred - {EXP}".format(app_name=glue_job_name, EXP=error_message))

    for record in log_record:
        try:
            # New File Details
            new_bucket_name = record['src_file_path'].split('/', 3)[2]
            logger.info("{app_name}: new_bucket_name = ".format(app_name=glue_job_name), new_bucket_name)
            new_file_key = record['src_file_path'].split('/', 3)[3] + '/' + record['src_file_name']
            logger.info("{app_name}: new_file_key =", new_file_key)

            # Check if validation is running for First time
            raw_data_s3_location = "s3://" + config_dict['validate_s3_output_bucket'] + "/" + config_dict['source'] + "/" + config_dict[
                'ingestion_subject']
            s3_latest_file_path = get_s3_latest_file(raw_data_s3_location)
            if s3_latest_file_path != '':
                # File present on s3 for comparison
                logger.info("{app_name}: File present on s3 for comparison - Comparison File S3 Path - {S3_LATEST_FILE_PATH}".format(
                    app_name=glue_job_name, S3_LATEST_FILE_PATH=s3_latest_file_path))

                # Comparison File Details
                comparison_bucket_name = s3_latest_file_path.split('/', 3)[2]
                logger.info("{app_name}: comparison_bucket_name = ".format(app_name=glue_job_name), comparison_bucket_name)
                comparison_file_key = s3_latest_file_path.split('/', 3)[3]
                logger.info("{app_name}: comparison_file_key =".format(app_name=glue_job_name), comparison_file_key)

                # Get File Size for New File & Comparison File
                new_file_size = get_s3_file_size(new_bucket_name, new_file_key)
                logger.info("{app_name}: new_file_size = ".format(app_name=glue_job_name), new_file_size)
                comparison_file_size = get_s3_file_size(comparison_bucket_name, comparison_file_key)
                logger.info("{app_name}: comparison_file_size = ".format(app_name=glue_job_name), comparison_file_size)

                # Size Validation
                get_size_validation(old_file_size=comparison_file_size, new_file_size=new_file_size,
                                    size_deviation=config_dict['expected_file_size_deviation'],
                                    old_file_path=s3_latest_file_path, new_file_path=record['src_file_path'] + '/' + record['src_file_name'])

                # Get row count
                new_file_count = get_dataframe_row_count(record['src_file_path'] + '/' + record['src_file_name'], config_dict['new_file_sheet_name'])
                logger.info("{app_name}: new_file_count = {NEW_FILE_COUNT}".format(app_name=glue_job_name, NEW_FILE_COUNT=new_file_count))
                comparison_file_count = get_dataframe_row_count(s3_latest_file_path, config_dict['comparison_file_sheet_name'])
                logger.info("{app_name}: comparison_file_count = {COMPARISON_FILE_COUNT}"
                            .format(app_name=glue_job_name, COMPARISON_FILE_COUNT=new_file_count))

                # Row count Validation
                get_row_count_validation(old_file_row_count=comparison_file_count, new_file_row_count=new_file_count,
                                         row_count_deviation=config_dict['expected_row_count_deviation'], old_file_path=s3_latest_file_path,
                                         new_file_path=record['src_file_path'] + '/' + record['src_file_name'])

                # Copy file from one bucket to another
                response, s3_output_path = copy_s3_file(config_dict, record)
                raw_file_name = s3_output_path.split('/')[-1]
                raw_folder_Name = s3_output_path.split(raw_file_name)[0]

                # Update Execution log table
                glue_endtime = datetime.datetime.now()
                glue_endtime2 = str(glue_endtime.strftime('%Y-%m-%d %H:%M:%S'))

                update_info_dict = {
                    'ID-Key': record['ID-Key'],
                    "raw_ingest_start_time": record['raw_ingest_start_time'],
                    "glue_validation_job_name": glue_job_name,
                    "glue_validation_job_runid": glue_job_id,
                    "glue_validation_starttime": glue_start_time,
                    "glue_validation_endtime": glue_endtime2,
                    "glue_validation_job_run_status": 'Completed',
                    "glue_validation_job_run_error": '',
                    "raw_data_count": str(new_file_count),
                    "raw_file_size": str(new_file_size),
                    "raw_file_name": raw_file_name,
                    "raw_folder_Name": raw_folder_Name,
                    "raw_ingest_end_time": glue_endtime2,
                    "raw_ingest_errors": '',
                    "is_raw_ingested": 'Yes',
                    "s3_file_validation_status": 'PASSED'
                }

                response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, 'sf_glue_validation_raw_end')
                logger.info("{app_name}: process_log_updation - response_code={RES_CODE} - attribute_changed_value={ATT_CHN_VAL} ".format(
                    app_name=glue_job_name,
                    RES_CODE=response_code,
                    ATT_CHN_VAL=attribute_changed_value))

            else:
                # No File is present on s3 for comparison. This is a first time ingestion to S3.So Validation is skipped
                logger.info("{app_name}: No File is present on s3 for comparison. This is a first time a file is ingested to S3. So Validation is "
                            "skipped".format(app_name=glue_job_name))

                # Get File Size for New File & Comparison File
                new_file_size = get_s3_file_size(new_bucket_name, new_file_key)
                logger.info("{app_name}: new_file_size = ".format(app_name=glue_job_name), new_file_size)

                # Get row count
                new_file_count = get_dataframe_row_count(record['src_file_path'] + '/' + record['src_file_name'], config_dict['new_file_sheet_name'])
                logger.info("{app_name}: new_file_count = {NEW_FILE_COUNT}".format(app_name=glue_job_name, NEW_FILE_COUNT=new_file_count))

                # Copy file from one bucket to another
                response, s3_output_path = copy_s3_file(config_dict, record)
                raw_file_name = s3_output_path.split('/')[-1]
                raw_folder_Name = s3_output_path.split(raw_file_name)[0]

                # Update Execution log table
                glue_endtime = datetime.datetime.now()
                glue_endtime2 = str(glue_endtime.strftime('%Y-%m-%d %H:%M:%S'))

                update_info_dict = {
                    'ID-Key': record['ID-Key'],
                    "raw_ingest_start_time": record['raw_ingest_start_time'],
                    "glue_validation_job_name": glue_job_name,
                    "glue_validation_job_runid": glue_job_id,
                    "glue_validation_starttime": glue_start_time,
                    "glue_validation_endtime": glue_endtime2,
                    "glue_validation_job_run_status": 'Completed',
                    "glue_validation_job_run_error": '',
                    "raw_data_count": str(new_file_count),
                    "raw_file_size": str(new_file_size),
                    "raw_file_name": raw_file_name,
                    "raw_folder_Name": raw_folder_Name,
                    "raw_ingest_end_time": glue_endtime2,
                    "raw_ingest_errors": '',
                    "is_raw_ingested": 'Yes',
                    "s3_file_validation_status": 'PASSED'
                }

                response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, 'sf_glue_validation_raw_end')
                logger.info("{app_name}: process_log_updation - response_code={RES_CODE} - attribute_changed_value={ATT_CHN_VAL} ".format(
                    app_name=glue_job_name,
                    RES_CODE=response_code,
                    ATT_CHN_VAL=attribute_changed_value))

        except Exception as e:
            error_message = str(e)
            validation_status = "FAILED"
            logger.error("{app_name}: EXCEPTION occurred - {EXP}".format(app_name=glue_job_name, EXP=error_message))

            # Update Execution log table
            glue_endtime = datetime.datetime.now()
            glue_endtime2 = str(glue_endtime.strftime('%Y-%m-%d %H:%M:%S'))

            update_info_dict = {
                'ID-Key': record['ID-Key'],
                "raw_ingest_start_time": record['raw_ingest_start_time'],
                "glue_validation_job_name": glue_job_name,
                "glue_validation_job_runid": glue_job_id,
                "glue_validation_starttime": glue_start_time,
                "glue_validation_endtime": glue_endtime2,
                "glue_validation_job_run_status": 'Failed',
                "glue_validation_job_run_error": error_message,
                "raw_data_count": '',
                "raw_column_count": '',
                "raw_file_name": '',
                "raw_folder_Name": '',
                "raw_ingest_end_time": '',
                "raw_ingest_errors": '',
                "is_raw_ingested": 'No',
                "s3_file_validation_status": validation_status
            }

            response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, 'sf_glue_validation_raw_end')
            logger.info("{app_name}: process_log_updation - response_code={RES_CODE} - attribute_changed_value={ATT_CHN_VAL} ".format(
                app_name=glue_job_name,
                RES_CODE=response_code,
                ATT_CHN_VAL=attribute_changed_value))

            # SNS NOTIFICATION
            sns_dict_failed = {
                'portal_name': portal_name,
                'glue_job_run_id': glue_job_id,
                'key_id': v_config_key,
                'glue_job_name': glue_job_name,
                'sns_error_msg': 'EXCEPTION occurred - {EXP}'.format(EXP=error_message)
            }
            utility_modules.glue_validation_sns_notification(sns_dict=sns_dict_failed, sns_status='failed')

            raise Exception("{app_name}: EXCEPTION occurred - {EXP}".format(app_name=glue_job_name, EXP=error_message))