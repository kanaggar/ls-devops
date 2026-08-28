import boto3
import io
# from io import StringIO
import pandas as pd
import utility_modules
import sys
from awsglue.utils import getResolvedOptions
import datetime
import logging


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
                                                                                       V_ENV=v_env)
    }
    logger.info("{app_name}: exit get_dynamodb_config function".format(app_name=glue_job_name))
    return config_dict


def get_log_record(config_dict):
    logger.info("{app_name}: start get_log_record function".format(app_name=glue_job_name))
    v_key_val_pattern = "{}-{}-".format(config_dict['source'], config_dict['ingestion_subject'])
    logger.info("{app_name}: v_key_val_pattern=".format(app_name=glue_job_name), v_key_val_pattern)

    response_code, log_record = utility_modules.scan_process_log(v_key_val_pattern, 'sf_automation_validation')

    if len(log_record) == 0:
        raise ValueError(
            "utility_modules method scan_process_log has fetched Zero records from execution log table")
    logger.info("{app_name}: exit get_log_record function".format(app_name=glue_job_name))
    return log_record


def get_s3_file_dataframe(log_record, file_type):
    logger.info("{app_name}: start get_s3_file_dataframe function".format(app_name=glue_job_name))
    bucket_name = log_record['src_file_path'].split('/', 3)[2]
    logger.info("{app_name}: bucket_name = ".format(app_name=glue_job_name), bucket_name)
    file_key = log_record['src_file_path'].split('/', 3)[3] + '/' + log_record['src_file_name']
    logger.info("{app_name}: file_key =".format(app_name=glue_job_name), file_key)

    response = s3.get_object(Bucket=bucket_name, Key=file_key)
    response_code = response['ResponseMetadata']['HTTPStatusCode']
    logger.info("{app_name}: response_code:".format(app_name=glue_job_name), response_code)
    if response_code != 200:
        raise RuntimeError("get_s3_file_dataframe: ERROR while reading file from s3, as response_code is not Equal to 200")

    data = response["Body"].read()

    logger.info("{app_name}: file_type = ".format(app_name=glue_job_name), file_type)

    if file_type.lower() == "csv":
        df = pd.read_csv(io.BytesIO(data), encoding='utf-16', delimiter="\t")
    else:
        raise Exception("Error in function get_s3_file_dataframe - Either File extension is not correct. Expected is '.csv' Or dataframe \
                        creation failed for file {TEXT}".format(TEXT=log_record['src_file_path']))
    logger.info("{app_name}: exit get_s3_file_dataframe function".format(app_name=glue_job_name))
    return df


def copy_s3_file(config_dict, log_record):
    logger.info("{app_name}: start copy_s3_file function".format(app_name=glue_job_name))
    input_bucket_name = log_record['src_file_path'].split('/', 3)[2]
    logger.info("{app_name}: input_bucket_name = ".format(app_name=glue_job_name), input_bucket_name)
    input_file_key = log_record['src_file_path'].split('/', 3)[3] + '/' + log_record['src_file_name']
    logger.info("{app_name}: input_file_key = ".format(app_name=glue_job_name), input_file_key)

    # For Partition
    v_year, v_month, v_day = datetime.datetime.today().strftime("%Y"), datetime.datetime.today().strftime("%m"), datetime.datetime.today(
    ).strftime("%d")

    v_target_s3_path = "{}/{}/year={}/month={}/day={}/{}".format(config_dict['source'], config_dict['ingestion_subject'],
                                                                 v_year, v_month, v_day,
                                                                 log_record['src_file_name']).split('.')[0] \
                       + '_' + str(datetime.datetime.now().strftime("%Y-%m-%d-%H:%M:%S")) \
                       + '.' + config_dict['file_type']
    logger.info("{app_name}: v_target_s3_path = ".format(app_name=glue_job_name), v_target_s3_path)

    s3_output_path = "s3://" + str(config_dict['validate_s3_output_bucket']) + '/' + str(v_target_s3_path)
    logger.info("{app_name}: s3_output_path =".format(app_name=glue_job_name), s3_output_path)

    response = s3.copy_object(
        Bucket=config_dict['validate_s3_output_bucket'],
        CopySource={'Bucket': input_bucket_name, 'Key': input_file_key},
        Key=v_target_s3_path
    )

    response_code = response['ResponseMetadata']['HTTPStatusCode']
    logger.info("{app_name}: response_code:".format(app_name=glue_job_name), response_code)
    if response_code != 200:
        raise RuntimeError("copy_s3_file: ERROR in copying the file to output bucket, as response_code is not Equal to 200")

    logger.info("{app_name}: exit copy_s3_file function".format(app_name=glue_job_name))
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
            s3_df = get_s3_file_dataframe(record, config_dict['file_type'])
            summary = "src_file_name={SRCFILE} - web_column_count={WEB_COL_CNT} - web_records_count={WEB_REC_CNT} - " \
                      "s3_df_column_count={S3_COL_CNT} - s3_df_record_count={S3_REC_CNT}".format(SRCFILE=record['src_file_name'],
                                                                                                 WEB_COL_CNT=record['web_column_count'],
                                                                                                 WEB_REC_CNT=record['web_records_count'],
                                                                                                 S3_COL_CNT=s3_df.shape[1],
                                                                                                 S3_REC_CNT=s3_df.shape[0])

            logger.info("{app_name}: {SUMMARY}".format(app_name=glue_job_name, SUMMARY=summary))

            # Validation
            if int(record['web_column_count']) == int(s3_df.shape[1]) and int(record['web_records_count']) == int(s3_df.shape[0]):
                validation_status = "PASSED"
                logger.info("{app_name}: validation_status={VAL_STATUS}".format(app_name=glue_job_name, VAL_STATUS=validation_status))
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
                    "raw_data_count": s3_df.shape[0],
                    "raw_column_count": s3_df.shape[1],
                    "raw_file_name": raw_file_name,
                    "raw_folder_Name": raw_folder_Name,
                    "raw_ingest_end_time": glue_endtime2,
                    "raw_ingest_errors": '',
                    "is_raw_ingested": 'Yes',
                    "s3_file_validation_status": validation_status
                }

                response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, 'sf_glue_validation_raw_end')
                logger.info("{app_name}: process_log_updation - response_code={RES_CODE} - attribute_changed_value={ATT_CHN_VAL} ".format(
                    app_name=glue_job_name,
                    RES_CODE=response_code,
                    ATT_CHN_VAL=attribute_changed_value))

                # SNS NOTIFICATION
                sns_dict_success = {
                    'portal_name': portal_name,
                    'glue_job_run_id': glue_job_id,
                    'key_id': v_config_key,
                    'glue_job_name': glue_job_name,
                    'sns_error_msg': '',
                    'summary': 'Validation Passed {SUMMARY}'.format(SUMMARY=summary)
                }
                utility_modules.glue_validation_sns_notification(sns_dict=sns_dict_success, sns_status='success')

            else:
                validation_status = "FAILED"
                logger.info("{app_name}: validation_status={VAL_STATUS}".format(app_name=glue_job_name, VAL_STATUS=validation_status))

                raise Exception(
                    "Validation Failed for file - {} present at S3 location - {} - {}".format(record['src_file_name'],
                                                                                              record['src_file_path'],
                                                                                              summary))

        except Exception as e:
            error_message = str(e)
            logger.error("{app_name}: EXCEPTION occurred - {EXP}".format(app_name=glue_job_name, EXP=error_message))
            validation_status = "FAILED"
            logger.error("{app_name}: validation_status={VAL_STATUS}".format(app_name=glue_job_name, VAL_STATUS=validation_status))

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
                'sns_error_msg': 'EXCEPTION occurred - {EXP}'.format(app_name=glue_job_name, EXP=error_message)
            }
            utility_modules.glue_validation_sns_notification(sns_dict=sns_dict_failed, sns_status='failed')

            raise Exception(e)