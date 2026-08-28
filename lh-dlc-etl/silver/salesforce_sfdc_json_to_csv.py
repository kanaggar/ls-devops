import logging
import sys

from awsglue.utils import getResolvedOptions

from datetime import datetime
import pandas as pd
import json
import math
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



def get_attribute_from_json_for_path(nested_dictionary, attribute_path):
    list_of_attributes = attribute_path.split('.')
    for attribute in list_of_attributes:
        if isinstance(nested_dictionary, dict) and attribute in nested_dictionary:
            nested_dictionary = nested_dictionary[attribute]
        else:
            return ''
    return nested_dictionary


def read_json_in_dataframe(str_records, metadata_dict):
    records = json.loads(str_records)
    data = []
    for record in records:
        record_data = {}
        for key, value in metadata_dict.items():
            if '.' in value:
                record_data[key] = get_attribute_from_json_for_path(record, value)
            else:
                record_data[key] = record.get(value, '')
        data.append(record_data)

    if len(data) == 0:
        empty_record_data = {}
        for key, value in metadata_dict.items():
            empty_record_data[key] = None
        data.append(empty_record_data)

    return pd.DataFrame(data)


def convert_unix_timestamp_to_utc_date(unix_time_millisecond):
    import datetime
    unix_time_seconds = unix_time_millisecond / 1000  # Convert milliseconds to seconds
    return datetime.datetime.fromtimestamp(unix_time_seconds, tz=datetime.timezone.utc)


def convert_unix_timestamp_to_date_format(unix_time_millisecond, date_format):
    #print("unix_time_millisecond: {}, date_format: {}".format(unix_time_millisecond, date_format))
    formatted_date = ""
    if (unix_time_millisecond is not None) and (unix_time_millisecond != '') and not (isinstance(unix_time_millisecond, float) and math.isnan(unix_time_millisecond)):
        utc_date = convert_unix_timestamp_to_utc_date(unix_time_millisecond)
        if date_format.__contains__('%fZ'):
            formatted_date = utc_date.strftime(date_format)[: -4] + "Z"
        elif date_format.__contains__('%f'):
            formatted_date = utc_date.strftime(date_format)[: -3]
        else:
            formatted_date = utc_date.strftime(date_format)
    return formatted_date


def remove_escape_character(text):
    if text is None:
        return
    else:
        new_text=text.replace("\n","\\n")
        return new_text


def get_file_to_read(app_name, record):
    v_raw_folder_name = record["raw_folder_name"]
    if v_raw_folder_name == '':
        logger.info("{app_name}: Job will not continue as source folder is not specified. Check raw_folder_name in process log entry.".format(app_name=app_name))
        raise ValueError("Job will not continue as source folder is not available. Check raw_folder_name in process log entry")

    v_raw_file_name = record['raw_file_name']
    if v_raw_file_name is '':
        logger.info("{app_name}: Job will not continue as source file name is not specified. Check raw_file_name in process log entry.".format(app_name=app_name))
        raise ValueError("Job will not continue as source file name is not available. Check raw_file_name in process log entry")

    if not v_raw_folder_name.startswith('s3://'):
        v_raw_folder_name = 's3://' + v_raw_folder_name

    file_to_read = "{}{}".format(v_raw_folder_name, v_raw_file_name)
    logger.info("{app_name}: source file to read :{file_to_read}".format(app_name=app_name, file_to_read=file_to_read))

    return file_to_read


def convert_to_csv(v_config_key):
    v_env = args['ENV'].lower().strip()
    logger.info("Environment = {v_env}".format(v_env=v_env))

    job_id = args['JOB_NAME']
    logger.info("JOB_ID={job_id}".format(job_id=job_id))

    AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)

    current_ts = datetime.now()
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
    v_output_file_name = config_record.get('output_file_name', 'output.csv')
    v_zone = config_record["processing_zone"]
    v_starting_zone = v_zone

    if v_starting_zone.lower() == 'process_start':
        v_end_zone = 'process_end'
    else:
        v_end_zone = v_zone

    v_base_s3_output_path = config_record["base_s3_output_path"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
    v_output_s3_folder = config_record['output_folder']
    v_process = config_record["RDS_pickup_location"]
    v_is_formatting_enabled = config_record["is_formatting_enabled"]
    v_date_format_conversion_dict = config_record["date_format_conversion_dict"]

    v_wf_name = config_record["wf_name"].format(ENV=ENV)

    v_metadata_dict = config_record["metadata_dict"]
    v_cols_order = eval(config_record["cols_order"])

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

    logger.info("{app_name}: Master Job starting for config-Key: {v_config_key} ".format(app_name=app_name, v_config_key=v_config_key))
    logger.info("{app_name}: v_args:{v_args}".format(app_name=app_name, v_args=args))

    v_key_val_pattern = "{}-{}-".format(v_data_source, v_ingestion_subject)
    logger.info("{app_name}: v_key_val_pattern=[{v_key_val_pattern}]".format(app_name=app_name, v_key_val_pattern=v_key_val_pattern))

    response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)
    logger.info("{app_name}: scan_process_log response_code: {response_code} ".format(app_name=app_name, response_code=response_code))

    fetched_records_count = len(records)
    logger.info("{app_name}: Number of config records fetched = {fetched_records_count}".format(app_name=app_name, fetched_records_count=fetched_records_count))

    if fetched_records_count > 0:
        # need to pick up the latest record
        latest_record = records[0]  # by default 1st record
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

                json_list_records = utility_modules.get_json_list_data_from_s3(file_to_read)
                df_to_write = read_json_in_dataframe(json_list_records, v_metadata_dict)
                #print("df_to_write columns:", df_to_write.columns)

                if v_is_formatting_enabled == "Y" and v_date_format_conversion_dict != {}:
                    for column_name, format_type in v_date_format_conversion_dict.items():
                        if column_name in df_to_write.columns:
                            #print("column name:{}, data:{}, format:{}".format(column_name, df_to_write[column_name], format_type))
                            df_to_write[column_name] = df_to_write[column_name].apply(lambda x: convert_unix_timestamp_to_date_format(x, format_type))

                if "shippingstreet" in df_to_write.columns:
                    df_to_write["shippingstreet"] = df_to_write["shippingstreet"].apply(remove_escape_character)

                if df_to_write is not None:
                    # add new column
                    df_to_write["input_file_name"] = file_to_read
                    v_output_file = v_output_path + v_output_file_name
                    final_df_row_count = df_to_write.shape[0]
                    df_to_write[v_cols_order].to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL, line_terminator='\r\n')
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
                            'raw_folder_name': record['raw_folder_name'], 'glue_process_job_id': job_id,
                            'glue_process_job_run_id': job_run_id, 'process_folder_name': v_process_folder_name,
                            'process_error': v_error_short, 'process_file_name': v_output_file_name,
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

