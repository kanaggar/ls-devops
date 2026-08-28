import io
import boto3, botocore
from botocore.exceptions import ClientError
from boto3.dynamodb.conditions import Key, Attr
from dateutil import parser
import json
import requests
import pandas as pd
from datetime import datetime
import pytz
import re
import sys
import zipfile
#import paramiko
from io import BytesIO
import gzip
import os
from boto3.s3.transfer import TransferConfig
import time
import functools
from datetime import datetime, timedelta
from ftplib import FTP_TLS,error_perm
from ftplib import FTP


# Set the desired multipart threshold value (1GB)
GB = 1024 ** 3
config = TransferConfig(multipart_threshold=1 * GB)

#####################################################################################################################################
glue_client = boto3.client("glue")
dynamodb = boto3.resource('dynamodb')
sns_client = boto3.client('sns')
s3_client = boto3.client('s3')
s3_resource = boto3.resource('s3')
secrets_manager_client = boto3.client('secretsmanager')

global v_env

v_envs_list = ['nonprod', 'preprod', 'prod', 'nonprod-test']
v_topic_name_pattern = 'lh-<env>-sns-topic-'
v_citrix_secret_name = 'lh-<env>-sm-citrix-sftp'
v_kpmg_secret_name = 'lh-<env>-sm-kpmg-sftp'
v_config_table_name = 'lh-<env>-ddb-data-pipeline-config'
v_process_log_table_name = 'lh-<env>-ddb-execution-log'
v_sftp_secret_name = ''
v_ga_secret_name = ''
#####################################################################################################################################

current_ts = datetime.now()
v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day

current_ts_formatted2 = str(current_ts.strftime('%Y%m%d%H%M%S'))
print("current_ts_formatted2=", current_ts_formatted2)


############################################### FETCHING ENV Variables ######################################################################################

def get_aws_account_id():
    client = boto3.client('sts')
    response = client.get_caller_identity()
    # print("response:",response)
    account_id = response['Account']
    return account_id


def get_aws_region_name():
    session = boto3.Session()
    region_name = session.region_name
    return region_name


def get_sns_topic_details(topic_name_pattern='lh-<env>-sns-topic-', env='nonprod'):
    # List all SNS topics
    response = sns_client.list_topics()
    # print("response['Topics']:",response['Topics'])

    # Extract the list of topic ARNs
    topic_arns = [topic['TopicArn'] for topic in response['Topics']]
    # print("topic_arns:",topic_arns)

    topic_name_pattern_final = topic_name_pattern.replace('<env>', env)

    # Filter the topic ARNs based on the pattern
    matching_topic_arns = [arn for arn in topic_arns if topic_name_pattern_final in arn.split(":")[-1] and (
            arn.split(":")[-1].endswith("-success") or arn.split(":")[-1].endswith("-failure"))]
    print("matching_topic_arns:", matching_topic_arns)

    matching_topic_arns_dict = {v.split("-")[-1] + "_arn_topic": v for v in matching_topic_arns}

    success_arn_topic = matching_topic_arns_dict["success_arn_topic"]
    print("success_arn_topic:", success_arn_topic)

    failure_arn_topic = matching_topic_arns_dict["failure_arn_topic"]
    print("failure_arn_topic:", failure_arn_topic)
    return success_arn_topic, failure_arn_topic


def export_dynamo_table_names(env):
    global config_table_name, process_log_table_name
    config_table_name = v_config_table_name.replace('<env>', env)
    process_log_table_name = v_process_log_table_name.replace('<env>', env)
    print("export_dynamo_table_names executed successfully..!!")
    print("DynamoDB table_names are:", config_table_name, process_log_table_name)


def get_aws_paramteres(env):
    v_env = env.lower()
    print("Obtained v_env=", v_env, " from the parent job")

    if v_env.lower() not in v_envs_list:
        raise ValueError(
            "The Environment in not CORRECT..!! its is passed as :{} , should be in {}".format(v_env, v_envs_list))

    # Get the AWS region name
    aws_region_name = get_aws_region_name()
    # Get the AWS account ID
    aws_account_id = get_aws_account_id()

    export_dynamo_table_names(v_env)
    return aws_account_id, aws_region_name, v_env


def get_glue_job_run_id(job_name):
    response = glue_client.get_job_runs(JobName=job_name)
    job_run_id = response["JobRuns"][0]["Id"]
    return job_run_id


#####################################################################################################################################
def prepare_log_info_items(log_dynamo_dict, v_raw_ingest_errors, v_is_raw_ingested):
    end_timestamp = datetime.today().strftime("%Y-%m-%d %H:%M:%S")

    try:
        v_id_key = log_dynamo_dict['id_key']
    except Exception:
        v_id_key = ""

    try:
        v_raw_ingest_start_time = log_dynamo_dict['raw_ingest_start_time']
    except Exception:
        v_raw_ingest_start_time = ""

    try:
        v_data_source = log_dynamo_dict['data_source']
    except Exception:
        v_data_source = ""

    try:
        v_glue_ingest_job_id = log_dynamo_dict['glue_ingest_job_id']
    except Exception:
        v_glue_ingest_job_id = ""

    try:
        v_glue_ingest_job_run_id = log_dynamo_dict['glue_ingest_job_run_id']
    except Exception:
        v_glue_ingest_job_run_id = ""

    try:
        v_ingestion_subject = log_dynamo_dict['ingestion_subject']
    except Exception:
        v_ingestion_subject = ""

    try:
        v_raw_file_name = log_dynamo_dict['raw_file_name']
    except Exception:
        v_raw_file_name = ""

    try:
        v_bucket_name = log_dynamo_dict['bucket_name']
    except Exception:
        v_bucket_name = ""

    try:
        v_target_s3_path = log_dynamo_dict['target_s3_path']
    except Exception:
        v_target_s3_path = ""

    try:
        v_src_create_date = log_dynamo_dict['src_create_date']
    except Exception:
        v_src_create_date = ""

    try:
        v_src_file_name = log_dynamo_dict['src_file_name']
    except Exception:
        v_src_file_name = ""

    try:
        v_src_file_path = log_dynamo_dict['src_file_path']
    except Exception:
        v_src_file_path = ""

    try:
        v_file_size = log_dynamo_dict['file_size']
    except Exception:
        v_file_size = ""
    try:
        v_filename = log_dynamo_dict['filename']
    except Exception:
        v_filename = ""
    try:
        v_output_csv_file_location = log_dynamo_dict['output_csv_file_location']
    except Exception:
        v_output_csv_file_location = ""
    try:
        v_output_parquet_file_location = log_dynamo_dict['output_parquet_file_location']
    except Exception:
        v_output_parquet_file_location = ""
    try:
        v_jde_spark_job_config_mappings_key = log_dynamo_dict['jde_spark_job_config_mappings_key']
    except Exception:
        v_jde_spark_job_config_mappings_key = ""
    try:
        v_jde_parquet_temp_folder = log_dynamo_dict['parquet_temp_folder']
    except Exception:
        v_jde_parquet_temp_folder = ""

    v_raw_folder_name = "s3://{}/{}".format(v_bucket_name, v_target_s3_path)
    log_insert_dict = {
        "ID-Key": v_id_key,
        "raw_ingest_start_time": v_raw_ingest_start_time,
        "data_source": v_data_source,
        "glue_ingest_job_id": v_glue_ingest_job_id,
        "glue_ingest_job_run_id": v_glue_ingest_job_run_id,
        "ingestion_subject": v_ingestion_subject,
        "src_file_size": v_file_size,
        "src_create_date": v_src_create_date,
        "src_file_name": v_src_file_name,
        "src_file_path": v_src_file_path,
        "raw_folder_name": v_raw_folder_name,
        "raw_file_name": v_raw_file_name,
        "raw_data_count": "",
        "raw_ingest_end_time": end_timestamp,
        "raw_ingest_errors": v_raw_ingest_errors,
        "is_raw_ingested": v_is_raw_ingested,
        "glue_process_job_id": "",
        "glue_process_job_run_id": "",
        "process_zone_quality_check": "",
        "process_file_name": "",
        "process_folder_name": "",
        "process_data_count": "",
        "process_start_time": "",
        "process_end_time": "",
        "process_error": "",
        "is_process_ingested": "",
        "glue_rds_job_id": "",
        "glue_rds_job_run_id": "",
        "rds_data_count": "",
        "rds_start_time": "",
        "rds_end_time": "",
        "rds_error": "",
        "is_rds_ingested": "",
        "glue_redshift_job_id": "",
        "glue_redshift_job_run_id": "",
        "redshift_data_count": "",
        "redshift_start_time": "",
        "redshift_end_time": "",
        "redshift_error": "",
        "is_redshift_ingested": "",
        "output_csv_file_location": v_output_csv_file_location,
        "output_parquet_file_location": v_output_parquet_file_location,
        "jde_spark_job_config_mappings_key": v_jde_spark_job_config_mappings_key,
        "parquet_temp_folder": v_jde_parquet_temp_folder,
        "jde_raw_bucket_name": v_bucket_name
    }
    return log_insert_dict


def process_metadata_dict_formation(params_dict):
    current_ts = datetime.now()
    current_ts_formatted = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    current_ts_formatted2 = str(current_ts.strftime('%Y%m%d%H%M%S'))
    print("current_ts_formatted=", current_ts_formatted)

    try:
        v_data_source = params_dict['data_source']
    except Exception:
        v_data_source = ""

    try:
        v_ingestion_subject = params_dict['ingestion_subject']
    except Exception:
        v_ingestion_subject = ""

    try:
        v_job_id = params_dict['job_id']
    except Exception:
        v_job_id = ""

    try:
        v_job_run_id = params_dict['job_run_id']
    except Exception:
        v_job_run_id = ""

    try:
        v_src_file_name = params_dict['src_file_name']
    except Exception:
        v_src_file_name = ""

    try:
        v_src_file_path = params_dict['src_file_path']
    except Exception:
        v_src_file_path = ""
    try:
        v_output_csv_file_location = params_dict['output_csv_file_location']
    except Exception:
        v_output_csv_file_location = ""

    try:
        v_output_parquet_file_location = params_dict['output_parquet_file_location']
    except Exception:
        v_output_parquet_file_location = ""
    try:
        v_jde_spark_job_config_mappings_key = params_dict['jde_spark_job_config_mappings_key']
    except Exception:
        v_jde_spark_job_config_mappings_key = ""

    try:
        v_src_create_date = params_dict['src_create_date']
    except Exception:
        v_src_create_date = current_ts_formatted

    try:
        v_src_file_size = params_dict['src_file_size']
    except Exception:
        v_src_file_size = ""

    v_key_val = "{}-{}-{}".format(v_data_source, v_ingestion_subject, current_ts_formatted2)
    print("v_key_val=", v_key_val)

    metadata_initial_insert_dict_formed = {
        "ID-Key": v_key_val,
        "data_source": v_data_source,
        "raw_ingest_start_time": current_ts_formatted,
        "glue_ingest_job_id": v_job_id,
        "glue_ingest_job_run_id": v_job_run_id,
        "ingestion_subject": v_ingestion_subject,
        "src_file_size": v_src_file_size,
        "src_create_date": v_src_create_date,
        "src_file_name": v_src_file_name,
        "src_file_path": v_src_file_path,
        "raw_data_count": "",
        "raw_column_count": "",
        "raw_file_size": "",
        "raw_folder_name": "",
        "raw_file_name": "",
        "raw_ingest_end_time": "",
        "raw_ingest_errors": "",
        "is_raw_ingested": "",
        "glue_process_job_id": "",
        "glue_process_job_run_id": "",
        "process_zone_quality_check": "",
        "process_file_name": "",
        "process_folder_name": "",
        "process_data_count": "",
        "process_start_time": "",
        "process_end_time": "",
        "process_error": "",
        "is_process_ingested": "",
        "glue_rds_job_id": "",
        "glue_rds_job_run_id": "",
        "rds_data_count": "",
        "rds_start_time": "",
        "rds_end_time": "",
        "rds_error": "",
        "is_rds_ingested": "",
        "glue_redshift_job_id": "",
        "glue_redshift_job_run_id": "",
        "redshift_data_count": "",
        "redshift_start_time": "",
        "redshift_end_time": "",
        "redshift_error": "",
        "is_redshift_ingested": "",
        "output_csv_file_location": v_output_csv_file_location,
        "output_parquet_file_location": v_output_parquet_file_location,
        "jde_spark_job_config_mappings_key": v_jde_spark_job_config_mappings_key
    }
    return metadata_initial_insert_dict_formed, v_key_val, current_ts_formatted


def process_log_insertion(metadata_initial_insert_dict):
    try:
        dynamodb_table = dynamodb.Table(process_log_table_name)
    except Exception as e:
        print("process_log_insertion: ERROR Captured during boto3 call:{}".format(e))
        raise e

    try:
        response = dynamodb_table.put_item(Item=metadata_initial_insert_dict)
        response_code = response['ResponseMetadata']['HTTPStatusCode']
    except Exception as e:
        print("process_log_insertion: ERROR Captured during actual data insertion:{}".format(e))
        raise e

    if response_code != 200:
        raise RuntimeError("process_log_insertion: ERROR in data scan, as response_code is not Equal to 200 ")

    return response_code


def create_update_expression_and_expression_attribute_string(dict_to_use, list_of_keys):
    if not bool(dict_to_use):
        return None, None  # return None if dict_to_use is empty
    if list_of_keys is None:
        list_of_keys = []  # return None if dict_to_use is empty

    v_update_expression = 'SET'
    v_expression_attribute_values = {}
    for k, v in dict_to_use.items():
        if k not in list_of_keys:
            v_update_expression = f'{v_update_expression} {k}=:k_{k},'
            v_expression_attribute_values[f':k_{k}'] = v
    v_update_expression = v_update_expression[0: -1]  # remove last comma
    return v_update_expression, v_expression_attribute_values


def update_execution_log_for_table_compare(updated_item_dict):
    return update_dynamodb_table_item(updated_item_dict, ['ID-Key', 'raw_ingest_start_time'], process_log_table_name)


def update_dynamodb_table_item(updated_item_dict, list_of_keys, dynamodb_table_name):
    try:
        dynamodb_table = dynamodb.Table(dynamodb_table_name)
    except Exception as e:
        print("process_log_update: ERROR Captured during boto3 call:{}".format(e))
        raise e

    current_ts_formatted = str(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    print(f"{current_ts_formatted}:  Updating dynamodb table {dynamodb_table}")

    if not set(list_of_keys).issubset(updated_item_dict.keys()):
        raise ValueError(f"Not all keys ({list_of_keys}) are present in dictionary {updated_item_dict}")

    v_keys_dict = {key: updated_item_dict[key] for key in updated_item_dict if key in list_of_keys}

    # create update expression using all attribute passed in the dictionary except keys
    v_update_expression, v_expression_attribute_values = create_update_expression_and_expression_attribute_string(updated_item_dict, v_keys_dict)

    response = dynamodb_table.update_item(
        Key=v_keys_dict,
        UpdateExpression=v_update_expression,
        ExpressionAttributeValues=v_expression_attribute_values,
        ReturnValues="UPDATED_NEW"
    )
    response_code = response['ResponseMetadata']['HTTPStatusCode']

    if response_code != 200:
        raise RuntimeError("dynamo_db_table_update: ERROR while updating item, as response_code is not Equal to 200 ")

    attribute_changed_value = response['Attributes']
    print(f'Updated attributes : {attribute_changed_value}')

    return attribute_changed_value


def process_log_updation(update_info_dict, zone):
    try:
        dynamodb_table = dynamodb.Table(process_log_table_name)
    except Exception as e:
        print("process_log_updation: ERROR Captured during boto3 call:{}".format(e))
        raise e

    current_ts = datetime.now()
    current_ts_formatted2 = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))

    try:
        v_key_val = update_info_dict['ID-Key']
    except Exception:
        raise ValueError("Primary Key data(ID-Key) was not passed into update_info_dict")

    try:
        v_raw_ingest_start_time = update_info_dict['raw_ingest_start_time']
    except Exception:
        raise ValueError("Sort Index Key data (raw_ingest_start_time) was not passed into update_info_dict")

    if zone.lower() == 'raw_start':
        try:
            v_is_raw_ingested = update_info_dict['is_raw_ingested']
        except Exception:
            v_is_raw_ingested = 'No'

        v_UpdateExpression = 'SET is_raw_ingested=:is_raw_ingested'
        v_ExpressionAttributeValues = {':is_raw_ingested': v_is_raw_ingested}

    if zone.lower() == 'redshift_start':
        try:
            v_is_redshift_ingested = update_info_dict['is_redshift_ingested']
        except Exception:
            v_is_redshift_ingested = 'No'

        v_UpdateExpression = 'SET is_redshift_ingested=:is_redshift_ingested'
        v_ExpressionAttributeValues = {':is_redshift_ingested': v_is_redshift_ingested}

    if zone.lower() == 'raw_end':
        try:
            v_raw_folder_name = update_info_dict['raw_folder_name']
        except Exception:
            v_raw_folder_name = ""

        try:
            v_raw_file_name = update_info_dict['raw_file_name']
        except Exception:
            v_raw_file_name = ""

        try:
            v_raw_ingest_errors = update_info_dict['raw_ingest_errors']
        except Exception:
            v_raw_ingest_errors = ""

        try:
            v_raw_data_count = update_info_dict['raw_data_count']
        except Exception:
            v_raw_data_count = ""

        if v_raw_ingest_errors == "":
            v_is_raw_ingested = "Yes"
        else:
            v_is_raw_ingested = ""

        v_ingest_end_time = current_ts_formatted2

        v_UpdateExpression = 'SET is_raw_ingested=:is_raw_ingested, ingest_end_time=:ingest_end_time, raw_folder_name=:raw_folder_name, raw_file_name=:raw_file_name, raw_ingest_errors=:raw_ingest_errors, raw_data_count=:raw_data_count'
        v_ExpressionAttributeValues = {':is_raw_ingested': v_is_raw_ingested, ':ingest_end_time': v_ingest_end_time,
                                       ':raw_folder_name': v_raw_folder_name, ':raw_ingest_errors': v_raw_ingest_errors,
                                       ':raw_file_name': v_raw_file_name, ':raw_data_count': v_raw_data_count
                                       }

    if zone.lower() == 'process_end':
        try:
            v_process_folder_name = update_info_dict['process_folder_name']
        except Exception:
            v_process_folder_name = ""

        try:
            v_process_file_name = update_info_dict['process_file_name']
        except Exception:
            v_process_file_name = ""

        try:
            v_process_error = update_info_dict['process_error']
        except Exception:
            v_process_error = ""

        try:
            v_process_data_count = update_info_dict['process_data_count']
        except Exception:
            v_process_data_count = ""

        try:
            v_glue_process_job_id = update_info_dict['glue_process_job_id']
        except Exception:
            v_glue_process_job_id = ""

        try:
            v_glue_process_job_run_id = update_info_dict['glue_process_job_run_id']
        except Exception:
            v_glue_process_job_run_id = ""

        try:
            v_process_start_time = update_info_dict['process_start_time']
        except Exception:
            v_process_start_time = ""

        if v_process_error == "":
            is_process_ingested = "Yes"
        else:
            is_process_ingested = ""

        v_process_end_time = current_ts_formatted2

        v_UpdateExpression = 'SET is_process_ingested=:is_process_ingested, process_folder_name=:process_folder_name, process_file_name=:process_file_name, process_error=:process_error, process_data_count=:process_data_count, process_start_time=:process_start_time, process_end_time=:process_end_time, glue_process_job_id=:glue_process_job_id, glue_process_job_run_id=:glue_process_job_run_id'
        v_ExpressionAttributeValues = {':is_process_ingested': is_process_ingested,
                                       ':process_folder_name': v_process_folder_name,
                                       ':process_file_name': v_process_file_name,
                                       ':process_error': v_process_error,
                                       ':process_data_count': v_process_data_count,
                                       ':process_start_time': v_process_start_time,
                                       ':process_end_time': v_process_end_time,
                                       ':glue_process_job_id': v_glue_process_job_id,
                                       ':glue_process_job_run_id': v_glue_process_job_run_id
                                       }

    if zone.lower() == 'rds_end':
        try:
            v_rds_error = update_info_dict['rds_error']
        except Exception:
            v_rds_error = ""

        try:
            v_rds_data_count = update_info_dict['rds_data_count']
        except Exception:
            v_process_data_count = ""

        try:
            v_rds_target_table = update_info_dict['rds_target_table']
        except Exception:
            v_rds_target_table = ""

        try:
            v_rds_start_time = update_info_dict['rds_start_time']
        except Exception:
            v_rds_start_time = ""

        try:
            v_glue_rds_job_id = update_info_dict['glue_rds_job_id']
        except Exception:
            v_glue_rds_job_id = ""

        try:
            v_glue_rds_job_run_id = update_info_dict['glue_rds_job_run_id']
        except Exception:
            v_glue_rds_job_run_id = ""

        if v_rds_error == "":
            is_rds_ingested = "Yes"
        else:
            is_rds_ingested = ""

        v_process_end_time = current_ts_formatted2

        v_UpdateExpression = 'SET is_rds_ingested=:is_rds_ingested, rds_error=:rds_error, rds_data_count=:rds_data_count, rds_end_time=:rds_end_time, rds_target_table=:rds_target_table, rds_start_time=:rds_start_time, glue_rds_job_id=:glue_rds_job_id, glue_rds_job_run_id=:glue_rds_job_run_id'
        v_ExpressionAttributeValues = {':is_rds_ingested': is_rds_ingested, ':rds_error': v_rds_error,
                                       ':rds_data_count': v_rds_data_count, ':rds_end_time': v_process_end_time,
                                       ':rds_target_table': v_rds_target_table,
                                       ':rds_start_time': v_rds_start_time, ':glue_rds_job_id': v_glue_rds_job_id,
                                       ':glue_rds_job_run_id': v_glue_rds_job_run_id
                                       }

    if zone.lower() == 'redshift_end':
        try:
            v_redshift_error = update_info_dict['redshift_error']
        except Exception:
            v_redshift_error = ""

        try:
            v_redshift_target_table = update_info_dict['redshift_target_table']
        except Exception:
            v_redshift_target_table = ""

        try:
            v_redshift_start_time = update_info_dict['redshift_start_time']
        except Exception:
            v_redshift_start_time = ""

        try:
            v_glue_redshift_job_id = update_info_dict['glue_redshift_job_id']
        except Exception:
            v_glue_redshift_job_id = ""

        try:
            v_glue_redshift_job_run_id = update_info_dict['glue_redshift_job_run_id']
        except Exception:
            v_glue_redshift_job_run_id = ""

        if v_redshift_error == "":
            is_redshift_ingested = "Yes"
        else:
            is_redshift_ingested = ""

        v_process_end_time = current_ts_formatted2

        v_UpdateExpression = 'SET is_redshift_ingested=:is_redshift_ingested, redshift_error=:redshift_error, redshift_end_time=:redshift_end_time, redshift_target_table=:redshift_target_table, redshift_start_time=:redshift_start_time, glue_redshift_job_id=:glue_redshift_job_id, glue_redshift_job_run_id=:glue_redshift_job_run_id'
        v_ExpressionAttributeValues = {':is_redshift_ingested': is_redshift_ingested,
                                       ':redshift_error': v_redshift_error,
                                       ':redshift_end_time': v_process_end_time,
                                       ':redshift_target_table': v_redshift_target_table,
                                       ':redshift_start_time': v_redshift_start_time,
                                       ':glue_redshift_job_id': v_glue_redshift_job_id,
                                       ':glue_redshift_job_run_id': v_glue_redshift_job_run_id
                                       }

    if zone.lower() == 'redshift_proc_end':
        try:
            v_raw_folder_name = update_info_dict['raw_folder_name']
        except Exception:
            v_raw_folder_name = ""

        try:
            v_raw_ingest_errors = update_info_dict['raw_ingest_errors']
        except Exception:
            v_raw_ingest_errors = ""

        try:
            v_last_run_proc_key = update_info_dict['last_run_proc_key']
        except Exception:
            v_last_run_proc_key = ""

        try:
            v_is_proc_completed = update_info_dict['is_proc_completed']
        except Exception:
            v_is_proc_completed = ""

        v_ingest_end_time = current_ts_formatted2

        v_UpdateExpression = 'SET ingest_end_time=:ingest_end_time, raw_folder_name=:raw_folder_name, raw_ingest_errors=:raw_ingest_errors,last_run_proc_key=:last_run_proc_key,is_proc_completed=:is_proc_completed'
        v_ExpressionAttributeValues = {':ingest_end_time': v_ingest_end_time, ':raw_folder_name': v_raw_folder_name,
                                       ':raw_ingest_errors': v_raw_ingest_errors, ':last_run_proc_key': v_last_run_proc_key, ':is_proc_completed': v_is_proc_completed}

    try:
        if zone.lower() == 'na':
            print("Nothing to update..!! as zone is passed as NA")
            response_code, attribute_changed_value = 'NA', 'NA'
        else:
            response = dynamodb_table.update_item(
                Key={'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time},
                UpdateExpression=v_UpdateExpression,
                ExpressionAttributeValues=v_ExpressionAttributeValues,
                ReturnValues="UPDATED_NEW"
            )
            response_code = response['ResponseMetadata']['HTTPStatusCode']
            print("Update response_code:", response_code)
            if response_code != 200:
                raise RuntimeError("process_log_updation: ERROR in data scan, as response_code is not Equal to 200 ")

            attribute_changed_value = response['Attributes']
            print("Update attribute_changed_value:", attribute_changed_value)

    except Exception as e:
        print("process_log_updation: ERROR Captured during actual data Update:{}".format(e))
        raise e
    return response_code, attribute_changed_value


def scan_process_log(v_key_val_pattern, v_process):
    try:
        dynamodb_table = dynamodb.Table(process_log_table_name)
    except Exception as e:
        print("scan_process_log: ERROR Captured during boto3 call:{}".format(e))
        raise e

    v_is_raw_ingested_column = 'is_raw_ingested'
    v_is_process_ingested_column = 'is_process_ingested'
    v_is_rds_ingested_column = 'is_rds_ingested'
    v_is_redshift_ingested_column = 'is_redshift_ingested'

    if v_process.lower() in ['raw2rds']:
        fe = Key('ID-Key').begins_with(v_key_val_pattern) & Attr('{}'.format(v_is_raw_ingested_column)).eq(
            'Yes') & Attr('{}'.format(v_is_rds_ingested_column)).eq('')
        pe = "raw_ingest_start_time, #IK, raw_folder_name, raw_file_name, src_create_date"
    elif v_process.lower() in ['process2rds']:
        fe = Key('ID-Key').begins_with(v_key_val_pattern) & Attr('{}'.format(v_is_raw_ingested_column)).eq(
            'Yes') & Attr('{}'.format(v_is_process_ingested_column)).eq('Yes') & Attr(
            '{}'.format(v_is_rds_ingested_column)).eq('')
        pe = "raw_ingest_start_time, #IK, process_folder_name, process_file_name, raw_file_name, src_create_date"
    elif v_process.lower() in ['process2redshift', 'process2outbound']:
        fe = Key('ID-Key').begins_with(v_key_val_pattern) & Attr('{}'.format(v_is_raw_ingested_column)).eq(
            'Yes') & Attr('{}'.format(v_is_process_ingested_column)).eq('Yes') & Attr(
            '{}'.format(v_is_redshift_ingested_column)).eq('')
        print("this redshift condition is true")
        pe = "raw_ingest_start_time, #IK, process_folder_name, process_file_name, raw_file_name, src_create_date"
    elif v_process.lower() in ['raw2process']:
        fe = Key('ID-Key').begins_with(v_key_val_pattern) & Attr('{}'.format(v_is_raw_ingested_column)).eq(
            'Yes') & Attr('{}'.format(v_is_process_ingested_column)).eq('')
        pe = "raw_ingest_start_time, #IK, raw_folder_name, raw_file_name, src_create_date"
        if (v_key_val_pattern.startswith('JDE')):
            pe = pe + ',' + ' jde_spark_job_config_mappings_key,jde_raw_bucket_name,parquet_temp_folder'
    else:
        raise ValueError("scan_process_log: v_process={} is un-Supported yet".format(v_process))

    ##pe = "raw_ingest_start_time, is_raw_ingested ,ingest_end_time , #IK"
    # pe = "raw_ingest_start_time , #IK ,raw_folder_name, raw_file_name"
    # Expression Attribute Names for Projection Expression only.
    ean = {'#IK': 'ID-Key'}  # aliases for reserved keywords

    try:
        response = dynamodb_table.scan(
            FilterExpression=fe,
            ProjectionExpression=pe,
            ExpressionAttributeNames=ean
        )
        # print("response = ", response)

    except Exception as e:
        print("scan_process_log: ERROR Captured during actual data scan:{}".format(e))
        raise e

    response_code = response['ResponseMetadata']['HTTPStatusCode']
    print("response_code:", response_code)
    if response_code != 200:
        raise RuntimeError(
            "scan_process_log: ERROR in data scan initial section, as response_code is not Equal to 200")

    data = response['Items']
    print("From INITIAL Phase of Pagination, Number of records:", len(data))

    while 'LastEvaluatedKey' in response:
        response = dynamodb_table.scan(ExclusiveStartKey=response['LastEvaluatedKey'],
                                       FilterExpression=fe,
                                       ProjectionExpression=pe,
                                       ExpressionAttributeNames=ean
                                       )

        response_code = response['ResponseMetadata']['HTTPStatusCode']
        print("response_code:", response_code)
        if response_code != 200:
            raise RuntimeError(
                "scan_process_log: ERROR in data scan in PAGINATION Section, as response_code is not Equal to 200 ")

        print("Current Phase of Pagination, Number of records:", len(response['Items']))
        data.extend(response['Items'])

    records = data  # response['Items']
    print("records:", records)
    print("After FULL Phase of Pagination, Number of records:", len(records))
    return response_code, records

def scan_dynamo_config_by_key(v_key_val):
    try:
        dynamodb_table = dynamodb.Table(config_table_name)
    except Exception as e:
        print("scan_process_log: ERROR Captured during boto3 call:{}".format(e))
        raise e

    fe = Key('ID-Key').eq(v_key_val) & Attr('is_active').eq('Y')
    pe = "raw_ingest_start_time , #IK"
    # Expression Attribute Names for Projection Expression only.
    ean = {'#IK': 'ID-Key'}  # aliases for reserved keywords
    print("in utilities v_key_val", v_key_val)
    try:
        response = dynamodb_table.scan(
            FilterExpression=fe
        )
        while 'LastEvaluatedKey' in response and len(response['Items']) == 0:
            response=dynamodb_table.scan(
                ExclusiveStartKey=response['LastEvaluatedKey'],
                FilterExpression=fe
            )
        return response
    except Exception as e:
        print("get_dynamo_config_by_key: ERROR Captured during actual data scan by Key:{}".format(e))
        raise e


def put_item_into_metadata_config_table(item_dictionary):
    try:
        dynamodb_table = dynamodb.Table(config_table_name)
    except Exception as e:
        print("put_item_into_metadata_config_table: ERROR Captured during boto3 call:{}".format(e))
        raise e

    try:
        response = dynamodb_table.put_item(Item=item_dictionary)
        response_code = response['ResponseMetadata']['HTTPStatusCode']
    except Exception as e:
        print("put_item_into_metadata_config_table: ERROR Captured during actual data insertion:{}".format(e))
        raise e

    if response_code != 200:
        raise RuntimeError(
            "put_item_into_metadata_config_table: ERROR in data scan, as response_code is not Equal to 200")

    return response_code


def drop_dynamodb_tables(dyn_resource=None):
    """
    Creates a DynamoDB table obj.

    :param dyn_resource: Either a Boto3 or DAX resource.
    :return: The newly created table.
    """
    if dyn_resource is None:
        dyn_resource = boto3.client('dynamodb')

    print(f"DROPPING DynamoTables")

    try:
        for tab in [config_table_name]:
            try:
                dyn_resource.delete_table(TableName=tab)
                print(f"Table '{tab}' deletion initiated.")

                # Wait for the table to be deleted
                dyn_resource.get_waiter('table_not_exists').wait(TableName=tab)
                print("{} table Got dropped..!!".format(tab))

            except Exception as e:
                if "requested resource not found" in str(e).lower():
                    print("Since Requested resource not found, So Dynamo Table:{} is not there to DROP..!!".format(tab))
                    pass
                else:
                    raise RuntimeError(
                        "ERROR which is something other than: Requested resource not found drop_dynamodb_tables: ERROR: {}".format(
                            e))
    except Exception as e:
        raise RuntimeError("ERROR execution of drop_dynamodb_tables: ERROR: {}".format(e))


def create_dlc_execution_log_table(dyn_resource=None):
    """
    Creates a DynamoDB table.

    :param dyn_resource: Either a Boto3 or DAX resource.
    :return: The newly created table.
    """
    if dyn_resource is None:
        dyn_resource = boto3.resource('dynamodb')

    params = {
        'TableName': process_log_table_name,
        'KeySchema': [
            {'AttributeName': 'ID-Key', 'KeyType': 'HASH'},
            {'AttributeName': 'raw_ingest_start_time', 'KeyType': 'RANGE'}
        ],
        'AttributeDefinitions': [
            {'AttributeName': 'ID-Key', 'AttributeType': 'S'},
            {'AttributeName': 'raw_ingest_start_time', 'AttributeType': 'S'}
        ],
        'BillingMode': 'PAY_PER_REQUEST'
    }
    print(f"Creating {process_log_table_name}...")
    try:
        table = dyn_resource.create_table(**params)
        table.wait_until_exists()
        print("{} table Got Created..!!".format(process_log_table_name))
    except Exception as e:
        if 'table already exists' in str(e).lower():
            print("{} table already exists".format(process_log_table_name))
        else:
            raise RuntimeError("ERROR execution of create_dlc_execution_log_table: ERROR: {}".format(e))


#        'ProvisionedThroughput': {
#            'ReadCapacityUnits': 5,
#            'WriteCapacityUnits': 5
#        }

def create_dlc_metadata_config_table(dyn_resource=None):
    """
    Creates a DynamoDB table.

    :param dyn_resource: Either a Boto3 or DAX resource.
    :return: The newly created table.
    """
    if dyn_resource is None:
        dyn_resource = boto3.resource('dynamodb')

    params = {
        'TableName': config_table_name,
        'KeySchema': [
            {'AttributeName': 'ID-Key', 'KeyType': 'HASH'},
            {'AttributeName': 'create_date', 'KeyType': 'RANGE'}
        ],
        'AttributeDefinitions': [
            {'AttributeName': 'ID-Key', 'AttributeType': 'S'},
            {'AttributeName': 'create_date', 'AttributeType': 'S'}
        ],
        'BillingMode': 'PAY_PER_REQUEST'
    }
    print(f"Creating {config_table_name}...")
    try:
        table = dyn_resource.create_table(**params)
        table.wait_until_exists()
        print("{} table Got Created..!!".format(config_table_name))
    except Exception as e:
        if 'table already exists' in str(e).lower():
            print("{} table already exists".format(config_table_name))
        else:
            raise RuntimeError("ERROR execution of create_dlc_metadata_config_table: ERROR: {}".format(e))


def get_secret(secret_name):
    config = get_secret_by_name(secret_name)

    # database_type = config['engine'].lower()
    # host = config['host']
    # port = config['port']
    # dbname = config['dbname']

    # url = config['url']
    ###url="jdbc:oracle:thin:@//modeln-rodb.cloud.modeln.com:4045/LFSCNSTG"
    # if database_type == 'oracle':
    #    url = f"jdbc:oracle:thin:@//{host}:{port}/{dbname}"
    # elif database_type == 'postgres':
    #    url = f"jdbc:postgresql://{host}:{port}/{dbname}"
    # else:
    #    url = f"jdbc:{database_type}://{host}:{port}/{dbname}"

    # driver_class = config['driver_class']
    ###driver_class="oracle.jdbc.driver.OracleDriver"
    username = config['username']
    password = config['password']
    return username, password  # , host, dbname, port


# secret_name="lfs-nonprod-jde-oracle"
# secret_name="lfs-nonprod-modeln-oracle"
# secret_name="lfs-nonprod-aurora-postgress-dlc_app_user"
# region_name="us-east-1"
# get_secret(secret_name,region_name)

def ssm_parameter_name(ssm_parameter_name):
    v_ssm_parameter_name = ssm_parameter_name
    # parameter_name = '/redshift/nonprod/jdbc-connection-url'
    ssm_client = boto3.client('ssm')
    response = ssm_client.get_parameter(
        Name=v_ssm_parameter_name,
        WithDecryption=False)  # Set to True if the parameter is encrypted

    # Extract the value from the response
    parameter_value = response['Parameter']['Value']
    print("Parameter Value:", parameter_value)
    # JDBC connection string
    # parameter_value = "jdbc:redshift://lh-nonprod-redshift-us-east-1.cubdjtzyh3qw.us-east-1.redshift.amazonaws.com:5439/nonprod-dlc
    # Remove the prefix
    connection_info = parameter_value.replace("jdbc:redshift://", "")
    # Split remaining string into host, port, and database
    host_port_database = connection_info.split("/")
    # Extract host and port
    host_port = host_port_database[0].split(":")
    host = host_port[0]
    port = int(host_port[1])
    # Extract database
    dbname = host_port_database[1]
    print("Host:", host)
    print("Port:", port)
    print("Database:", dbname)
    return host, dbname, port


def s3_path_dtls_valid_n_create(s3_path_list):
    s3_flg = False
    for s3_path_dtls in s3_path_list:
        s3_path_arr = s3_path_dtls.split('~')
        bucket_name = str(s3_path_arr[0])
        key_prefix = str(s3_path_arr[1])
        result = s3_client.list_objects_v2(Bucket=bucket_name, Prefix=key_prefix)
        if 'Contents' in result:
            s3_flg = True
        else:
            print("Prefix is absent, may be initial Run.., hence creating it..!!")
            response = s3_client.put_object(Bucket=bucket_name, Key=key_prefix)
            response_code = response['ResponseMetadata']['HTTPStatusCode']
            if response_code == 200:
                print("Prefix got created successfully")
                s3_flg = True
            else:
                s3_flg = False
        if not s3_flg:
            break
    return s3_flg


def s3_write(sftp_server, sftp_file_name, bucket_name, folder_path, file_name):
    flg = False
    error_msg = ''
    print("sftp_server:{}, sftp_file_name:{}, bucket_name:{}, folder_path:{}, file_name:{}".format(sftp_server,
                                                                                                   sftp_file_name,
                                                                                                   bucket_name,
                                                                                                   folder_path,
                                                                                                   file_name))
    try:
        ftp_file = io.BytesIO()
        sftp_server.retrbinary("RETR " + sftp_file_name, ftp_file.write)
        ftp_file.seek(0)
        s3_resource.Object(bucket_name, folder_path + file_name).put(Body=ftp_file)
        flg = True
    except botocore.exceptions.ClientError as e:
        if e.response['Error']['Code'] == 'NoSuchBucket':
            error_msg = "Bucket_Name:{}-Error Message:{}".format(bucket_name, str(e.response['Error']['Message']))
    return flg, error_msg


def copy_s3_file(source_bucket_name, source_file_key, destination_bucket_name, destination_file_key):
    try:
        copy_source = {
            'Bucket': source_bucket_name,
            'Key': source_file_key
        }
        s3_client.copy(copy_source, destination_bucket_name, destination_file_key)
        print(f"File '{source_file_key}' copied successfully from '{source_bucket_name}' to '{destination_bucket_name}'")
    except Exception as e:
        print(f"Error copying file: {e}")


def write_sftp_to_s3(sftp_server, sftp_file_name, bucket_name, folder_path, file_name):
    flg = False
    error_msg = ''
    print("sftp_server:{}, sftp_file_name:{}, bucket_name:{}, folder_path:{}, file_name:{}".format(sftp_server, sftp_file_name, bucket_name, folder_path, file_name))
    try:
        with BytesIO() as data:
            print('Downloading file from SFTP.. to S3')
            sftp_server.getfo(sftp_file_name, data)
            data.seek(0)
            s3_client.upload_fileobj(data, bucket_name, folder_path + file_name, Config=config)
        flg = True
    except botocore.exceptions.ClientError as e:
        if e.response['Error']['Code'] == 'NoSuchBucket':
            error_msg = "Bucket_Name:{}-Error Message:{}".format(bucket_name, str(e.response['Error']['Message']))
    return flg, error_msg

def delete_file_from_sftp(sftp_server, sftp_file_name,v_ftp_flag):
    flg = False
    error_msg = ''
    print("sftp_server:{}, sftp_file_name:{}".format(sftp_server, sftp_file_name))
    
    try:
        print('Deleting file from SFTP...')
        if v_ftp_flag.lower()=='y':
            sftp_server.delete(sftp_file_name)
        else:
            sftp_server.remove(sftp_file_name)
        flg = True
    except FileNotFoundError as e:
        error_msg = "File not found: {}".format(sftp_file_name)
    except PermissionError as e:
        error_msg = "Permission denied: {}".format(sftp_file_name)
    except Exception as e:
        error_msg = "An error occurred: {}".format(str(e))
    
    return flg, error_msg

def unzip_zipfile(bucket_name, folder_path, file_name, target_path):
    flg = False
    error_msg = ''
    try:
        response = s3_client.get_object(Bucket=bucket_name, Key=folder_path + file_name)
        print('response=', response)
        zip_data = response['Body'].read()
        # print('Zip data=',zip_data)
        with io.BytesIO(zip_data) as zip_buffer:
            with zipfile.ZipFile(zip_buffer) as zip_ref:
                for file_info in zip_ref.infolist():
                    print('File info=', file_info)
                    file_extension = file_info.filename.split('.')[-1]
                    if file_extension.lower() not in ['xlsx', 'pdf']:
                        output_key = f"{target_path}{file_info.filename}"
                        print('Output Key', output_key)
                        with zip_ref.open(file_info.filename) as file_obj:
                            s3_client.put_object(Bucket=bucket_name, Key=output_key, Body=file_obj)
        flg = True
    except botocore.exceptions.ClientError as e:
        if e.response['Error']['Code'] == 'NoSuchBucket':
            error_msg = "Bucket_Name:{}-Error Message:{}".format(bucket_name, str(e.response['Error']['Message']))
    return flg, error_msg, bucket_name, output_key

def unzip_zipfile_append_zip_name(bucket_name, folder_path, file_name, target_path,zip_file_name):
    flg = False
    error_msg = ''
    try:
        response = s3_client.get_object(Bucket=bucket_name, Key=folder_path + file_name)
        print('response=', response)
        zip_data = response['Body'].read()
        # print('Zip data=',zip_data)
        with io.BytesIO(zip_data) as zip_buffer:
            with zipfile.ZipFile(zip_buffer) as zip_ref:
                for file_info in zip_ref.infolist():
                    print('File info=', file_info)
                   

                    file_extension = file_info.filename.split('.')[-1]
                    if file_extension.lower() not in ['xlsx', 'pdf']:
                        #dot_index = file_name.rfind('.')
                        extracted_file_name = file_info.filename.split('/')[-1]
                        name_wo_extention = extracted_file_name.split('.')[0]
                        print(f"File name: {name_wo_extention}")
                        print(f"Extension: {file_extension}")
                        file_extension= "."+file_extension
                        name_wo_extention= name_wo_extention+"-"
                        output_key = f"{target_path}{name_wo_extention}{zip_file_name}{file_extension}"

                        #extension = file_name[dot_index + 1:]

                        #zip_file_name= zip_file_name +"/"
                        #output_key = f"{target_path}{zip_file_name}{file_info.filename}"
                        print('Output Key', output_key)
                        
                        with zip_ref.open(file_info.filename) as file_obj:
                            s3_client.put_object(Bucket=bucket_name, Key=output_key, Body=file_obj)
        flg = True
    except botocore.exceptions.ClientError as e:
        if e.response['Error']['Code'] == 'NoSuchBucket':
            error_msg = "Bucket_Name:{}-Error Message:{}".format(bucket_name, str(e.response['Error']['Message']))
    return flg, error_msg, bucket_name, output_key


def get_s3_folders_files_list(raw_data_s3_location):
    raw_bucket_name = raw_data_s3_location.split("s3://")[1].split("/")[0]
    s3_prefix = raw_data_s3_location.split("s3://")[1].split(raw_bucket_name + "/")[1]

    response = s3_client.list_objects_v2(Bucket=raw_bucket_name, Prefix=s3_prefix)
    # print("response=",response)
    response_code = response['ResponseMetadata']['HTTPStatusCode']
    print("response_code:", response_code)
    if response_code != 200:
        raise RuntimeError("get_s3_folders_files_list: ERROR in s3 list objects, as response_code is not Equal to 200")

    contents = response['Contents']
    keys = []
    for content in contents:
        if content['Key'].split(".")[-1].lower() in ['csv', 'xls', 'xlsx']:
            keys.append("s3://" + raw_bucket_name + "/" + content['Key'])
    print("keys:", keys)
    print("Number of keys:", len(keys))
    return keys


def get_next_month(year_portion, month_portion):
    next_month = int(month_portion) + 1
    if len(str(next_month)) == 1:
        next_month = '0{}'.format(next_month)
    if next_month == 13:
        next_month = '01'
        year_portion = str(int(year_portion) + 1)
    return year_portion, next_month


def get_json_data_from_s3(json_file_with_full_path):
    bucket_name = json_file_with_full_path.split("s3://")[1].split("/")[0]
    key_with_prefix = json_file_with_full_path.split("s3://")[1].split(bucket_name + "/")[1]
    print("bucket_name=", bucket_name)
    print("key_with_prefix=", key_with_prefix)
    try:
        content_object = s3_resource.Object(bucket_name, key_with_prefix)
        file_content = content_object.get()['Body'].read().decode('utf-8')
        json_content = json.loads(file_content)
    except Exception as e:
        raise RuntimeError("ERROR in get_json_data_from_s3 module, Error Details:{}".format(e))
    # print("json_content", json_content)
    return json_content


def get_json_list_data_from_s3(json_file_with_full_path):
    bucket_name = json_file_with_full_path.split("s3://")[1].split("/")[0]
    key_with_prefix = json_file_with_full_path.split("s3://")[1].split(bucket_name + "/")[1]
    print("bucket_name=", bucket_name)
    print("key_with_prefix=", key_with_prefix)
    try:
        content_object = s3_resource.Object(bucket_name, key_with_prefix)
        file_content = content_object.get()['Body'].read().decode('utf-8')
    except Exception as e:
        raise RuntimeError("ERROR in get_json_list_data_from_s3 module, Error Details:{}".format(e))
    # print("file_content:", file_content)
    return file_content


def write_file_to_s3(output_bucket_name, output_file_name, output_file_content):
    # Upload the JSON data to S3
    response = s3_client.put_object(Bucket=output_bucket_name, Key=output_file_name, Body=output_file_content)

    # Parsing Response
    print("response=", response)
    response_code = response['ResponseMetadata']['HTTPStatusCode']
    print("response_code:", response_code)
    if response_code != 200:
        raise RuntimeError(
            "write_file_to_s3: ERROR in data write as file onto s3, as response_code is not Equal to 200")

    return response_code


def write_bulk_file_to_s3(output_bucket_name, output_file_name, output_file_content):
    # Upload the JSON data to S3
    # response = s3_client.put_object(Bucket=output_bucket_name, Key=output_file_name, Body=output_file_content)
    response = s3_client.create_multipart_upload(Bucket=output_bucket_name, Key=output_file_name)
    upload_id = response['UploadId']

    parts = []
    part_number = 1
    offset = 0
    chunk_size = 10 * 1024 * 1024  # 10MB chunk size (adjust as needed)
    while offset < len(output_file_content):
        part_content = output_file_content[offset:offset + chunk_size]
        part_response = s3_client.upload_part(
            Bucket=output_bucket_name,
            Key=output_file_name,
            PartNumber=part_number,
            UploadId=upload_id,
            Body=part_content
        )
        parts.append({'PartNumber': part_number, 'ETag': part_response['ETag']})
        offset += chunk_size
        part_number += 1

    response = s3_client.complete_multipart_upload(
        Bucket=output_bucket_name,
        Key=output_file_name,
        UploadId=upload_id,
        MultipartUpload={'Parts': parts}
    )
    etag = response['ETag']
    return etag


################################### BELOW VARIABLES ARE ONLY TO BE MODIFIED (as per the need) ###############################################################################
def get_env_parameters(bootstrap_json_file_with_full_path, v_env):
    # bootstrap_json_file_with_full_path = args['BOOTSTRAP_JSON_CONFIG_WITH_ABSOLUTE_PATH'].strip()
    print("bootstrap_json_file_with_full_path=", bootstrap_json_file_with_full_path)
    bootstrap_json_content = get_json_data_from_s3(bootstrap_json_file_with_full_path)
    print("bootstrap_json_content=", bootstrap_json_content)

    v_aws_account = bootstrap_json_content["aws_accounts_mapping"][v_env]
    v_aws_region = bootstrap_json_content["aws_regions"][v_env]

    return v_aws_account, v_aws_region


######################### EMAIL Notification Related Functions #######################################################################

def message_content_success(v_env, log_dynamodb_items_dict, action, layer_type='WORKFLOW'):
    info_type = action

    success_arn_topic, failure_arn_topic = get_sns_topic_details(v_topic_name_pattern, v_env)
    print("message_content_success: SNS Topics in use are:", success_arn_topic, failure_arn_topic)

    try:
        wf_name = log_dynamodb_items_dict['wf_name']
        error_msg = 'NA'

        subject, msg_map = email_msg_content(log_dynamodb_items_dict, wf_name, layer_type, error_msg, v_env, info_type)

        publish_email_notification(json.dumps(msg_map, indent=4), subject, success_arn_topic)
        email_notification = "Success"
    except Exception as e:
        # print(e)
        print('Error getting for mail notification process, ERROR: {}'.format(e))
        raise e
    return email_notification


def message_content(log_dynamodb_items_dict, error_msg, layer_type, v_env):
    info_type = 'FAILURE'
    success_arn_topic, failure_arn_topic = get_sns_topic_details(v_topic_name_pattern, v_env)
    print("message_content: SNS Topics in use are:", success_arn_topic, failure_arn_topic)

    try:
        if layer_type in ['RAW', 'DB_RAW']:
            job_name = log_dynamodb_items_dict['glue_ingest_job_id']
        elif layer_type == 'PROCESS':
            job_name = log_dynamodb_items_dict['glue_process_job_id']
        elif layer_type in ['RDS_LOAD', 'RDS_PROC_CALL']:
            job_name = log_dynamodb_items_dict['glue_rds_job_id']
        elif layer_type in ['REDSHIFT_COPY_CALL', 'REDSHIFT_PROC_CALL', 'REDSHIFT_OUTBOUND']:
            job_name = log_dynamodb_items_dict['glue_redshift_job_id']
        elif layer_type == 'DW_LH_TABLE_COMPARE':
            job_name = log_dynamodb_items_dict['glue_db_compare_job_id']
        else:
            job_name = log_dynamodb_items_dict['glue_job_id']

        if 'WARNING' in error_msg.upper():
            info_type = 'WARNING'

        subject, msg_map = email_msg_content(log_dynamodb_items_dict, job_name, layer_type, error_msg, v_env, info_type)
        publish_email_notification(json.dumps(msg_map, indent=4), subject, failure_arn_topic)
        email_notification = "Success"
    except Exception as e:
        # print(e)
        print('Error getting for mail notification process, ERROR: {}'.format(e))
        raise e
    return email_notification


def publish_email_notification(msg, sub, targetArn):
    try:
        # print("publish_email_notification: sub:",sub)
        # print("publish_email_notification: msg:",msg)
        # print("publish_email_notification: targetArn:",targetArn)
        response = sns_client.publish(
            TargetArn=targetArn,
            Message=msg,
            Subject=sub[0:100]  # SNS works max 100 characters
        )
    except Exception as e:
        # print(e)
        print('publish_email_notification: Error Publishing messages onto SNS topic, ERROR: {}'.format(e))
        raise e
    return response


def email_msg_content(log_dynamodb_items_dict, glue_job_id, layer_type, error_msg, v_env, info_type='FAILURE'):
    if layer_type in ['RAW', 'DB_RAW']:
        subject = "{}, ENV:{}, Raw Ingestion:{}".format(info_type, v_env, glue_job_id)
    elif layer_type == 'PROCESS':
        subject = "{}, ENV:{}, Process Execution:{}".format(info_type, v_env, glue_job_id)
    elif layer_type in ['RDS_LOAD', 'RDS_PROC_CALL']:
        subject = "{}, ENV:{}, RDS Execution:{}".format(info_type, v_env, glue_job_id)
    elif layer_type in ['REDSHIFT_COPY_CALL', 'REDSHIFT_PROC_CALL']:
        subject = "{}, ENV:{}, Redshift Execution:{}".format(info_type, v_env, glue_job_id)
    elif layer_type == 'WORKFLOW':
        subject = "{}, ENV:{}, WORKFLOW Execution:{}".format(info_type, v_env, glue_job_id)
    else:
        subject = "{}, ENV:{}, Other Process:{}".format(info_type, v_env, glue_job_id)

    msg_body = email_msg_body(layer_type, log_dynamodb_items_dict, error_msg, v_env)
    return subject, msg_body


def email_msg_body(layer_type, log_dynamodb_items_dict, error_msg, v_env):
    msg = ''

    try:
        key_id = log_dynamodb_items_dict['id_key']
    except Exception:
        key_id = "NA"

    try:
        wf_name = log_dynamodb_items_dict['wf_name']
    except Exception:
        wf_name = "NA"

    if layer_type == 'RAW' and len(log_dynamodb_items_dict) > 0:
        glue_ingest_job_run_id, app_name, src_file_name = log_dynamodb_items_dict['glue_ingest_job_run_id'], \
            log_dynamodb_items_dict['app_name'], log_dynamodb_items_dict[
            'src_file_name']
        msg = {
            'ENV': v_env,
            'ID-Key': key_id,
            'glue_ingest_job_run_id': glue_ingest_job_run_id,
            'app_name': app_name,
            'src_file_name': src_file_name,
            'wf_name': wf_name,
            'error_msg': error_msg
        }

    elif layer_type == 'DB_RAW' and len(log_dynamodb_items_dict) > 0:
        glue_ingest_job_run_id, app_name, incremental_fetch_expr, current_query_being_run, raw_ingestion_output_path = \
            log_dynamodb_items_dict['glue_ingest_job_run_id'], \
                log_dynamodb_items_dict['app_name'], \
                log_dynamodb_items_dict['incremental_fetch_expr'], \
                log_dynamodb_items_dict['current_query_being_run'], \
                log_dynamodb_items_dict['raw_ingestion_output_path']

        msg = {
            'ENV': v_env,
            'ID-Key': key_id,
            'glue_ingest_job_run_id': glue_ingest_job_run_id,
            'app_name': app_name,
            'raw_ingestion_output_path': raw_ingestion_output_path,
            'incremental_fetch_expr': incremental_fetch_expr,
            'current_query_being_run': current_query_being_run,
            'wf_name': wf_name,
            'error_msg': error_msg
        }

    elif layer_type == 'PROCESS' and len(log_dynamodb_items_dict) > 0:
        glue_process_job_run_id, app_name, process_folder_name, process_file_name, src_file_name = \
            log_dynamodb_items_dict['glue_process_job_run_id'], \
                log_dynamodb_items_dict['app_name'], \
                log_dynamodb_items_dict['process_folder_name'], \
                log_dynamodb_items_dict['process_file_name'], \
                log_dynamodb_items_dict['src_file_name']

        msg = {
            'ENV': v_env,
            'ID-Key': key_id,
            'glue_process_job_run_id': glue_process_job_run_id,
            'app_name': app_name,
            'process_folder_name': process_folder_name,
            'process_file_name': process_file_name,
            'src_file_name': src_file_name,
            'wf_name': wf_name,
            'error_msg': error_msg
        }

    elif layer_type == 'RDS_LOAD' and len(log_dynamodb_items_dict) > 0:
        glue_rds_job_run_id, input_data_path, rds_schema, target_table_name = \
            log_dynamodb_items_dict['glue_rds_job_run_id'], \
                log_dynamodb_items_dict['input_data_path'], \
                log_dynamodb_items_dict['rds_schema'], \
                log_dynamodb_items_dict['target_table_name']

        msg = {
            'ENV': v_env,
            'ID-Key': key_id,
            'glue_rds_job_run_id': glue_rds_job_run_id,
            'input_data_path': input_data_path,
            'rds_schema': rds_schema,
            'target_table_name': target_table_name,
            'wf_name': wf_name,
            'error_msg': error_msg
        }

    elif layer_type == 'RDS_PROC_CALL' and len(log_dynamodb_items_dict) > 0:
        glue_rds_job_run_id, procedure_to_call, target_table_name = \
            log_dynamodb_items_dict['glue_rds_job_run_id'], \
                log_dynamodb_items_dict['procedure_to_call'], \
                log_dynamodb_items_dict['target_table_name']

        msg = {
            'ENV': v_env,
            'ID-Key': key_id,
            'glue_rds_job_run_id': glue_rds_job_run_id,
            'procedure_to_call': procedure_to_call,
            'target_table_name': target_table_name,
            'wf_name': wf_name,
            'error_msg': error_msg
        }

    elif layer_type == 'REDSHIFT_COPY_CALL' and len(log_dynamodb_items_dict) > 0:
        glue_redshift_job_run_id, input_data_path, redshift_schema, target_table_name = \
            log_dynamodb_items_dict['glue_redshift_job_run_id'], \
                log_dynamodb_items_dict['input_data_path'], \
                log_dynamodb_items_dict['redshift_schema'], \
                log_dynamodb_items_dict['target_table_name']

        msg = {
            'ENV': v_env,
            'ID-Key': key_id,
            'glue_redshift_job_run_id': glue_redshift_job_run_id,
            'input_data_path': input_data_path,
            'redshift_schema': redshift_schema,
            'target_table_name': target_table_name,
            'wf_name': wf_name,
            'error_msg': error_msg
        }

    elif layer_type == 'REDSHIFT_PROC_CALL' and len(log_dynamodb_items_dict) > 0:
        glue_redshift_job_run_id, procedure_to_call = log_dynamodb_items_dict['glue_redshift_job_run_id'], \
            log_dynamodb_items_dict['procedure_to_call']

        msg = {
            'ENV': v_env,
            'ID-Key': key_id,
            'glue_redshift_job_run_id': glue_redshift_job_run_id,
            'procedure_to_call': procedure_to_call,
            'wf_name': wf_name,
            'error_msg': error_msg
        }

    elif layer_type == 'WORKFLOW' and len(log_dynamodb_items_dict) > 0:
        log_dynamodb_items_dict['ENV'] = v_env
        msg = log_dynamodb_items_dict
    else:
        log_dynamodb_items_dict['ENV'] = v_env
        log_dynamodb_items_dict['error_msg'] = error_msg
        msg = log_dynamodb_items_dict

    return msg


def get_secret_by_name(secret_name):
    secret_json = ''
    try:
        get_secret_value_response = secrets_manager_client.get_secret_value(
            SecretId=secret_name
        )
        secret_string = get_secret_value_response['SecretString']
        secret_json = json.loads(secret_string)
    except ClientError as e:
        raise e
    return secret_json

def retry_with_exponential_backoff(max_retries=5, base_delay=1):
    def decorator_retry(func):
        @functools.wraps(func)
        def wrapper_retry(*args, **kwargs):
            retries = 0
            while retries < max_retries:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    print(f"Attempt {retries + 1} failed: {e}")
                    sleep_time = base_delay * (2 ** retries)
                    print(f"Retrying in {sleep_time} seconds...")
                    time.sleep(sleep_time)
                    retries += 1
            raise Exception(f"Failed after {max_retries} attempts")
        return wrapper_retry
    return decorator_retry

@retry_with_exponential_backoff(max_retries=15, base_delay=1)
def get_ga_server_conn(secret_name):
    ga_creds = get_secret_by_name(secret_name)
    return ga_creds

@retry_with_exponential_backoff(max_retries=15, base_delay=1)
def get_ftp_server_conn(env):
    secret_name = v_citrix_secret_name.replace('<env>', env)
    sftp_conn_dtls = get_secret_by_name(secret_name)
    ftp_client = ImplicitFTP_TLS()
    ftp_client.connect(host=sftp_conn_dtls.get('sftp_host'), port=int(sftp_conn_dtls.get('sftp_port')))
    ftp_client.login(user=sftp_conn_dtls.get('sftp_username'), passwd=sftp_conn_dtls.get('sftp_password'))
    ftp_client.prot_p()
    return ftp_client

@retry_with_exponential_backoff(max_retries=15, base_delay=1)
def get_ftp_kpmg_conn_privatekey(env):
    from paramiko import SSHClient, AutoAddPolicy, RSAKey
    secret_name = v_kpmg_secret_name.replace('<env>', env)
    sftp_conn_dtls = get_secret_by_name(secret_name)
    hostname = sftp_conn_dtls.get('sftp_host')
    port = int(sftp_conn_dtls.get('sftp_port'))
    username = sftp_conn_dtls.get('sftp_username')
    private_key = sftp_conn_dtls.get('sftp_private_key').replace('\\n', '\n')
    ssh_key = RSAKey.from_private_key(io.StringIO(private_key))

    # Establish the SSH connection
    ssh_client = SSHClient()
    ssh_client.set_missing_host_key_policy(AutoAddPolicy())
    ssh_client.connect(hostname=hostname, port=port, username=username, pkey=ssh_key)
    sftp = ssh_client.open_sftp()
    print(sftp)

    return sftp

@retry_with_exponential_backoff(max_retries=15, base_delay=1)
def get_ftp_server_kpmg_conn(env):
    from paramiko import SSHClient, AutoAddPolicy
    secret_name = v_kpmg_secret_name.replace('<env>', env)
    sftp_conn_dtls = get_secret_by_name(secret_name)
    ssh_client = SSHClient()
    ssh_client.set_missing_host_key_policy(AutoAddPolicy())
    ssh_client.connect(hostname=sftp_conn_dtls['sftp_host'],
                       port=int(sftp_conn_dtls['sftp_port']),
                       username=sftp_conn_dtls['sftp_username'],
                       password=sftp_conn_dtls['sftp_password'])
    sftp = ssh_client.open_sftp()
    print(sftp)
    return sftp

def get_ftp_server_conn_secret_name(env, secret_name):
    secret_name = secret_name.replace('<env>', env)
    sftp_conn_dtls = get_secret_by_name(secret_name)
    
    ftp_client = FTP()
    ftp_client.connect(host=sftp_conn_dtls.get('host'), port=int(sftp_conn_dtls.get('port')))
    ftp_client.login(user=sftp_conn_dtls.get('username'), passwd=sftp_conn_dtls.get('password'))
    #ftp_client.prot_p()  # Switch to secure data connection

    return ftp_client


def get_sftp_server_conn(env, v_sftp_secret_name):
    from paramiko import SSHClient, AutoAddPolicy
    secret_name = v_sftp_secret_name.replace('<env>', env)
    sftp_conn_dtls = get_secret_by_name(secret_name)
    ssh_client = SSHClient()
    ssh_client.set_missing_host_key_policy(AutoAddPolicy())
    ssh_client.connect(hostname=sftp_conn_dtls['host'],
                       port=int(sftp_conn_dtls['port']),
                       username=sftp_conn_dtls['username'],
                       password=sftp_conn_dtls['password'])
    sftp = ssh_client.open_sftp()
    print(sftp)
    return sftp



def get_s3_conn(env, v_s3_secret_name): 
    secret_name = v_s3_secret_name.replace('<env>', env)
    s3_conn_dtls = get_secret_by_name(secret_name)
    access_key = s3_conn_dtls['AccessKey']
    secret_key = s3_conn_dtls['SecretKey']
    return access_key,secret_key


def ftp_dlc_files_dtls(sftp_server, file_path, file_pattern):
    print("file_path:{}".format(file_path))
    sftp_server.cwd(file_path)
    file_pattern_name = re.compile(f'{file_pattern}')
    # sftp_file_list_path = sftp_server.nlst()
    sftp_file_list_path = [f for f in sftp_server.nlst() if file_pattern_name.match(f)]
    print("sftp_file_list_path:{}".format(sftp_file_list_path))
    sftp_file_path = {}
    inc = 0
    for file_name in sftp_file_list_path:
        sftp_full_path = "{},{}".format(file_path, file_name)
        inc += 1
        folder_name = file_name.split('.')[0]
        sftp_file_path[folder_name + "~" + str(inc)] = sftp_full_path
    return sftp_file_path


def sftp_dlc_files_dtls(sftp_server, file_path, file_pattern):
    print("file_path:{}".format(file_path))
    sftp_server.chdir(file_path)
    print(sftp_server.listdir())
    # sftp_server.cwd(file_path)
    file_pattern_name = re.compile(f'{file_pattern}')
    # sftp_file_list_path = sftp_server.nlst()
    sftp_file_list_path = [f for f in sftp_server.listdir() if file_pattern_name.match(f)]
    print("sftp_file_list_path:{}".format(sftp_file_list_path))
    sftp_file_path = {}
    inc = 0
    for file_name in sftp_file_list_path:
        sftp_full_path = "{},{}".format(file_path, file_name)
        inc += 1
        folder_name = file_name.split('.')[0]
        sftp_file_path[folder_name + "~" + str(inc)] = sftp_full_path
    return sftp_file_path


def create_and_upload_csv_with_header(data, column_names, s3_path, s3_bucket_name):
    # Create a temporary in-memory file object
    import csv
    with open('/tmp/data.csv', 'w', newline='') as csvfile:
        writer = csv.writer(csvfile)
        # Write the column names as the header
        writer.writerow(column_names)
        # Write the data rows
        writer.writerows(data)

    # Upload the CSV file to S3
    s3_client.upload_file('/tmp/data.csv', s3_bucket_name, s3_path)
    print(f"Uploaded data with header to S3: {s3_path}")
    os.remove('/tmp/data.csv')


def extract_s3_info(s3_uri):
    # Split the URI into parts
    parts = s3_uri.replace("s3://", "").split("/", 1)
    bucket = parts[0]
    file_key = parts[1] if len(parts) > 1 else ""
    return bucket, file_key


def download_from_s3(bucket, key):
    local_path = '/tmp/' + os.path.basename(key)
    try:
        s3_client.head_object(Bucket=bucket, Key=key)
        print(f"File found in S3: {key}")
        s3_client.download_file(bucket, key, local_path)
    except Exception as e:
        print(f"File not found in S3: {key} (Reason: {e})")
        raise e
    return local_path

def send_email(sender, recipient, subject, body, aws_region):
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText
    from email.mime.base import MIMEBase
    from email import encoders
    ses_client = boto3.client('ses', region_name=aws_region)
    msg = MIMEMultipart()
    msg['From'] = sender
    msg['To'] = ', '.join(recipient)
    msg['Subject'] = subject

    # Email body
    msg.attach(MIMEText(body, 'plain'))

    try:
        response = ses_client.send_raw_email(
            Source=sender,
            Destinations=recipient,
            RawMessage={
                'Data': msg.as_string(),
            }
        )
        print(f"Email sent! Message ID: {response['MessageId']}")
    except Exception as e:
        print(f"Error sending email: {e}")


def upload_to_s3(local_output_file, s3_bucket, s3_output_path_key):
    try:
        s3_client.upload_file(local_output_file, s3_bucket, s3_output_path_key)
    except Exception as e:
        print(f"{local_output_file} file could not be uploaded to S3: (Reason: {e})")
        raise e


def send_email_with_attachment(sender, recipient, subject, body, attachment_path, aws_region):
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText
    from email.mime.base import MIMEBase
    from email import encoders
    ses_client = boto3.client('ses', region_name=aws_region)
    msg = MIMEMultipart()
    msg['From'] = sender
    msg['To'] = ', '.join(recipient)
    msg['Subject'] = subject

    # Email body
    msg.attach(MIMEText(body, 'plain'))

    # Attachment
    part = MIMEBase('application', 'octet-stream')
    try:
        with open(attachment_path, 'rb') as attachment:
            part.set_payload(attachment.read())
        encoders.encode_base64(part)
        part.add_header(
            'Content-Disposition',
            f'attachment; filename= {os.path.basename(attachment_path)}',
        )
        msg.attach(part)
    except Exception as e:
        print(f"Error: Attachment file not found: {attachment_path}")

    try:
        response = ses_client.send_raw_email(
            Source=sender,
            Destinations=recipient,
            RawMessage={
                'Data': msg.as_string(),
            }
        )
        print(f"Email sent! Message ID:{response['MessageId']}")
    except Exception as e:
        print(f"Error sending email: {e}")


def send_email_with_attachment_with_spe_filename(sender, recipient, subject, body, attachment_path, aws_region):
    # Create SES client
    import quopri
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText
    from email.mime.base import MIMEBase
    from email import encoders
    from email.header import Header
    from urllib.parse import quote
    
    ses_client = boto3.client('ses', region_name=aws_region)

    # Create a multipart message
    msg = MIMEMultipart()
    msg['From'] = sender
    msg['To'] = ', '.join(recipient)
    msg['Subject'] = subject

    # Attach the body of the email
    msg.attach(MIMEText(body, 'plain'))

    # Prepare the attachment
    part = MIMEBase('application', 'octet-stream')
    try:
        with open(attachment_path, 'rb') as attachment:
            part.set_payload(attachment.read())
        encoders.encode_base64(part)
        
        # Get the filename as is
        filename = os.path.basename(attachment_path)
        
        # Properly encode filename with special characters using Header
        part.add_header(
            'Content-Disposition',
            'attachment',
            filename=Header(filename, 'utf-8').encode()
        )
        
        msg.attach(part)
    except Exception as e:
        print(f"Error: {e}: {attachment_path}")
        return

    # Send email using SES
    try:
        response = ses_client.send_raw_email(
            Source=sender,
            Destinations=recipient,
            RawMessage={
                'Data': msg.as_string(),
            }
        )
        print(f"Email sent! Message ID: {response['MessageId']}")
    except Exception as e:
        print(f"Error sending email: {e}")


def send_email_with_multiple_attachments(sender, recipient, subject, body, attachment_paths, aws_region):
    ses_client = boto3.client('ses', region_name=aws_region)
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText
    from email.mime.base import MIMEBase
    from email import encoders

    msg = MIMEMultipart()
    msg['From'] = sender
    msg['To'] = ', '.join(recipient)
    msg['Subject'] = subject

    # Email body
    msg.attach(MIMEText(body, 'plain'))

    # Attachments
    for attachment_path in attachment_paths:
        try:
            part = MIMEBase('application', 'octet-stream')
            with open(attachment_path, 'rb') as attachment:
                part.set_payload(attachment.read())
            encoders.encode_base64(part)
            part.add_header(
                'Content-Disposition',
                f'attachment; filename="{os.path.basename(attachment_path)}"',
            )
            msg.attach(part)
        except FileNotFoundError:
            print(f"Error: Attachment file not found: {attachment_path}")
        except Exception as e:
            print(f"Error attaching file {attachment_path}: {e}")
            continue

    try:
        response = ses_client.send_raw_email(
            Source=sender,
            Destinations=recipient,
            RawMessage={
                'Data': msg.as_string(),
            }
        )
        print(f"Email sent! Message ID: {response['MessageId']}")
    except Exception as e:
        print(f"Error sending email: {e}")
        raise e


def get_ftp_file_modified_timestamp(sftp_server, sftp_file_name):
    remote_file_timestamp = sftp_server.sendcmd("MDTM " + sftp_file_name)[4:].strip()
    mod_time = str(parser.parse(remote_file_timestamp))
    utc_timestamp = datetime.strptime(mod_time, '%Y-%m-%d %H:%M:%S').astimezone(pytz.timezone('US/Eastern')).strftime(
        "%Y-%m-%d %H:%M:%S")
    return utc_timestamp


def get_sftp_file_modified_timestamp(sftp_client, sftp_file_name):
    file_attributes = sftp_client.stat(sftp_file_name)
    modification_time = datetime.fromtimestamp(file_attributes.st_mtime)
    target_timezone = pytz.timezone('US/Eastern')
    utc_timestamp = pytz.utc.localize(modification_time).astimezone(target_timezone).strftime("%Y-%m-%d %H:%M:%S")
    return utc_timestamp


def get_ingested_file_last_dt_from_process_log_table(file_path, file_name, ingestion_subject):
    config_table = dynamodb.Table(process_log_table_name)

    try:
        response = config_table.scan(
            FilterExpression=Attr('src_file_path').eq(file_path) & Attr('src_file_name').eq(file_name) & Attr(
                'ingestion_subject').eq(ingestion_subject),
            ProjectionExpression='src_create_date'
        )
        response_code = response['ResponseMetadata']['HTTPStatusCode']
        print("From Initial Phase of Pagination response_code:", response_code)
        if response_code != 200:
            raise RuntimeError(
                "scan_process_log: ERROR in data scan initial section, as response_code is not Equal to 200")

        data = response['Items']
        print("From Initial Phase of Pagination, Number of records:", len(data))

        while 'LastEvaluatedKey' in response:
            response = config_table.scan(ExclusiveStartKey=response['LastEvaluatedKey'],
                                         FilterExpression=Attr('src_file_path').eq(file_path) & Attr(
                                             'src_file_name').eq(file_name) & Attr('ingestion_subject').eq(
                                             ingestion_subject),
                                         ProjectionExpression='src_create_date'
                                         )

            response_code = response['ResponseMetadata']['HTTPStatusCode']
            print("From Loop Phase of Pagination response_code:", response_code)
            if response_code != 200:
                raise RuntimeError(
                    "scan_process_log: ERROR in data scan in PAGINATION Section, as response_code is not Equal to 200")

            print("Current Phase of Pagination, Number of records:", len(response['Items']))
            data.extend(response['Items'])

    except ClientError as e:
        print('Error inside get_ingested_file_last_dt_from_process_log_table:', e)

    ingested_file_create_dt = data
    print("Records:", data)
    print("Number of records:", len(data))
    return ingested_file_create_dt

def create_and_upload_csv_with_header(data, column_names, s3_path,s3_bucket_name):

  # Create a temporary in-memory file object
  import csv
  with open('/tmp/data.csv', 'w', newline='') as csvfile:
    writer = csv.writer(csvfile)
    # Write the column names as the header
    writer.writerow(column_names)
    # Write the data rows
    writer.writerows(data)

  # Upload the CSV file to S3
  s3_client.upload_file('/tmp/data.csv', s3_bucket_name, s3_path)
  print(f"Uploaded data with header to S3: {s3_path}")
  os.remove('/tmp/data.csv')


def get_salesforce_data(query, secret_name):
    # Fetch Salesforce credentials from AWS secret Manager
    creds = get_secret_by_name(secret_name)

    v_username = creds['username']
    #v_password = creds['password']
    client_id = creds['client_id']
    client_secret = creds['client_secret']
    login_url = creds['login_url']

    # body = "grant_type=password&client_id=" + client_id + "&client_secret=" + client_secret \
    #        + "&username=" + v_username + "&password=" + v_password
    body = "grant_type=client_credentials&client_id=" + client_id \
           + "&client_secret=" + client_secret
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    response = requests.post(login_url, headers=headers, data=body)

    v_access_token = response.json().get('access_token')
    v_instance_url = response.json().get('instance_url')
    # API endpoint
    full_url = v_instance_url + '/services/data/v58.0/query?q=' + query
    headers = {'Authorization': 'Bearer ' + v_access_token}
    # Fetching Data
    resp = requests.get(full_url, headers=headers)
    data = resp.json()
    # Convert Data into DataFrame
    #df = pd.DataFrame(data)
    return data




def extract_s3_file_info(bucket_name, prefix=""):
    import logging
    logger = logging.getLogger(__name__)
    logging.basicConfig(level=logging.DEBUG)
    s3_client = boto3.client('s3')
    paginator = s3_client.get_paginator('list_objects_v2')
    try:
        all_contents=[]
        for page in paginator.paginate(Bucket=bucket_name, Prefix=prefix):
            all_contents.extend(page.get('Contents', []))
        if not all_contents:
            logger.info("No files found in the specified S3 bucket and prefix.")
            return None, None, None
        item = all_contents[0]
        timestamp = item['LastModified'].strftime('%Y-%m-%d %H:%M:%S')
        filename = item['Key'].split('/')[-1]
        filesize = item['Size']
        filesize_str = f"{filesize} bytes"

        return timestamp, filename, filesize_str
    except ClientError as error:
        logger.error(f"Error accessing S3:{error}")
        return None, None, None


def get_bulk_salesforce_data(query, entity_name, secret_name):
    # Fetch Salesforce credentials from AWS secret Manager
    from simple_salesforce import Salesforce
    creds = get_secret_by_name(secret_name)

    client_id = creds['client_id']
    client_secret = creds['client_secret']
    login_url = creds['login_url']

    body = "grant_type=client_credentials&client_id=" + client_id \
           + "&client_secret=" + client_secret
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    response = requests.post(login_url, headers=headers, data=body)

    v_access_token = response.json().get('access_token')
    v_instance_url = response.json()["instance_url"]
    sf = Salesforce(instance_url=v_instance_url, session_id=v_access_token)

    result = sf.bulk.__getattr__(entity_name).query(query)
    return result

def download_from_s3(bucket, key):
    local_path = '/tmp/' + os.path.basename(key)
    s3_client.download_file(bucket, key, local_path)
    return local_path


import ftplib
import ssl


class ImplicitFTP_TLS(ftplib.FTP_TLS):
    """FTP_TLS subclass that automatically wraps sockets in SSL to support implicit FTPS."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._sock = None

    @property
    def sock(self):
        """Return the socket."""
        return self._sock

    @sock.setter
    def sock(self, value):
        """When modifying the socket, ensure that it is ssl wrapped."""
        if value is not None and not isinstance(value, ssl.SSLSocket):
            value = self.context.wrap_socket(value)
        self._sock = value


################################################# Standalone TESTINGs ####################################################################################


# if __name__ == '__main__':
#    create_dlc_metadata_config_table()
#    print(f"Created dlc_metadata_config table.")
#    create_dlc_execution_log_table()
#    print(f"Created dlc_execution_log table.")

def update_bulk2_salesforce_data(bucket_name, s3_file_name, entity_name, secret_name):
    # Fetch Salesforce credentials from AWS secret Manager
    from simple_salesforce import Salesforce
    from tempfile import NamedTemporaryFile

    creds = get_secret_by_name(secret_name)

    client_id = creds['client_id']
    client_secret = creds['client_secret']
    login_url = creds['login_url']

    body = "grant_type=client_credentials&client_id=" + client_id \
           + "&client_secret=" + client_secret
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    response = requests.post(login_url, headers=headers, data=body)

    v_access_token = response.json().get('access_token')
    v_instance_url = response.json()["instance_url"]
    sf = Salesforce(instance_url=v_instance_url, session_id=v_access_token)

    with NamedTemporaryFile() as tmp:
        temporary_filename = '/tmp/{}'.format("csv_temp_file_name")
        s3_client.download_file(bucket_name,s3_file_name,temporary_filename)

    result = "sf.bulk2.{}.update(temporary_filename)".format(entity_name)
    return eval(result)


def failed_bulk2_salesforce_data(sf_job_run_id, entity_name, secret_name):
    # Fetch Salesforce credentials from AWS secret Manager
    from simple_salesforce import Salesforce

    creds = get_secret_by_name(secret_name)

    client_id = creds['client_id']
    client_secret = creds['client_secret']
    login_url = creds['login_url']

    body = "grant_type=client_credentials&client_id=" + client_id \
           + "&client_secret=" + client_secret
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    response = requests.post(login_url, headers=headers, data=body)

    v_access_token = response.json().get('access_token')
    v_instance_url = response.json()["instance_url"]
    sf = Salesforce(instance_url=v_instance_url, session_id=v_access_token)

    result = "sf.bulk2.{}.get_failed_records(sf_job_run_id)".format(entity_name)
    return eval(result)


def get_jde_connection_params_from_secret_manager(secret_name):
    params = get_secret_by_name(secret_name)
    #jdbc_url = f"jdbc:oracle:thin:@{params['host']}:{params['port']}/{params['dbname']}"
    jdbc_url = params['jdbc_url']
    username = params['username']
    password = params['password']
    return jdbc_url, username, password

def copy_files_with_date_pattern(source_bucket_name, destination_bucket_name,bucket_key, filename_prefix, v_final_s3_path):

  

    print(f"source_bucket_name:  {source_bucket_name}")
    print(f"destination_bucket_name:  {destination_bucket_name}")
    print(f"bucket_key:  {bucket_key}")
    print(f"filename_prefix:  {filename_prefix}")

    s3 = boto3.resource('s3')
    source_bucket = s3.Bucket(source_bucket_name)
    target_bucket = s3.Bucket(destination_bucket_name)

    try:
        # Get the current date
        current_date = datetime.now()

        # Subtract 2 days
        date_minus_two_days = current_date - timedelta(days=2)

        # Format the date as YYYYMMDD
        formatted_date = date_minus_two_days.strftime('%Y%m%d')

        print(f"formatted_date:  {formatted_date}")

        prefix = f"{bucket_key}/{filename_prefix}"
        
        print(f"prefix: {prefix}")        

        for obj in source_bucket.objects.filter(Prefix = prefix):
            print(f"obj: {obj}")
            if formatted_date and not re.search(formatted_date, obj.key):
                continue

            copy_source = {
                'Bucket': source_bucket.name,
                'Key': obj.key
            }
            file_name = obj.key.split('/')[-1]
            print(f'File Name : {file_name}')
            target_bucket.copy(copy_source, f'{v_final_s3_path}{file_name}')
            print(f"Copied {obj.key} to {target_bucket.name}")
            
    except Exception as e:
        print(f"Error copying file: {e}")

def check_file_exists(bucket, key):
    try:
        s3_client.head_object(Bucket=bucket, Key=key)
        return True
    except s3_client.exceptions.ClientError as e:
        if e.response['Error']['Code'] == '404':
            return False
        else:
            # Handle any other errors
            raise e

def copy_file_to_destination(source_bucket, source_key, destination_bucket, destination_key):
    try:
        copy_source = {
            'Bucket': source_bucket,
            'Key': source_key
        }
        s3_client.copy_object(CopySource=copy_source, Bucket=destination_bucket, Key=destination_key)
        print(f'File {source_key} copied to {destination_bucket}/{destination_key}')
    except Exception as e:
        print(f'Failed to copy file: {str(e)}')
        sys.exit(1)

def copy_files_with_curr_date_pattern(source_bucket_name, destination_bucket_name, bucket_key, filename_prefix,
                                 v_final_s3_path):
    print(f"source_bucket_name:  {source_bucket_name}")
    print(f"destination_bucket_name:  {destination_bucket_name}")
    print(f"bucket_key:  {bucket_key}")
    print(f"filename_prefix:  {filename_prefix}")

    s3 = boto3.resource('s3')
    source_bucket = s3.Bucket(source_bucket_name)
    target_bucket = s3.Bucket(destination_bucket_name)

    try:
        # Get the current date
        current_date = datetime.now()

        # Subtract 2 days
        curr_date = current_date
        formatted_date = curr_date.strftime('%Y%m%d')
        file_name = f'{filename_prefix}_{formatted_date}.csv'
        print(file_name)
        source_key = f'{bucket_key}/{file_name}'
        v_destination_key=f'{v_final_s3_path}{file_name}'


        file_exists = check_file_exists(source_bucket_name, source_key)

        if file_exists:
            print(f'File {source_key} exists in S3.')
            # Copy the file to the destination bucket
            copy_file_to_destination(source_bucket_name, source_key, destination_bucket_name, v_destination_key)
        else:
            print(f'File {source_key} does not exist in S3. Failing the job.')
            sys.exit(1)  # Exit the script with a non-zero status to indicate failure

    except Exception as e:
        print(f"Error copying file: {e}")

def send_mail_with_ses(sender, recipient, subject, body, aws_region):
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText
    from email.mime.base import MIMEBase
    from email import encoders
    ses_client = boto3.client('ses', region_name=aws_region)
    msg = MIMEMultipart()
    msg['From'] = sender
    msg['To'] = ', '.join(recipient)
    msg['Subject'] = subject

    # Email body
    msg.attach(MIMEText(body, 'plain'))

    try:
        response = ses_client.send_raw_email(
            Source=sender,
            Destinations=recipient,
            RawMessage={
                'Data': msg.as_string(),
            }
        )
        print(f"Email sent! Message ID:{response['MessageId']}")
    except Exception as e:
        print(f"Error sending email: {e}")