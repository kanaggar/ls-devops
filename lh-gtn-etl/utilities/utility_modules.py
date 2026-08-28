import boto3
from botocore.exceptions import ClientError
from boto3.dynamodb.conditions import Key, Attr
import json
import datetime

#####################################################################################################################################
glue_client = boto3.client("glue")
dynamodb = boto3.resource('dynamodb')
sns_client = boto3.client('sns')

global v_app,v_env


###################################
v_app = "lh" ###
v_envs_list = ['nonprod','preprod','prod','nonprod-test']
#v_topic_name_pattern='-gtn-sns-topic-'
v_topic_name_pattern='-sns-topic-'
#####################################################################################################################################

current_ts = datetime.datetime.now()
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



def get_sns_topic_details(topic_name_pattern='-sns-topic-',env='nonprod',app='lh'):
    # Create an SNS client
    sns_client = boto3.client('sns')

    # List all SNS topics
    response = sns_client.list_topics()
    # print("response['Topics']:",response['Topics'])

    # Extract the list of topic ARNs
    topic_arns = [topic['TopicArn'] for topic in response['Topics']]
    # print("topic_arns:",topic_arns)

    topic_name_pattern_final="-"+env+topic_name_pattern
    
    # Filter the topic ARNs based on the pattern
    matching_topic_arns = [arn for arn in topic_arns if topic_name_pattern_final in arn.split(":")[-1] and arn.split(":")[-1].startswith(app+"-") and (
                arn.split(":")[-1].endswith("-success") or arn.split(":")[-1].endswith("-failure"))]
    print("matching_topic_arns:", matching_topic_arns)

    matching_topic_arns_dict = {v.split("-")[-1] + "_arn_topic": v for v in matching_topic_arns}

    success_arn_topic = matching_topic_arns_dict["success_arn_topic"]
    print("success_arn_topic:", success_arn_topic)

    failure_arn_topic = matching_topic_arns_dict["failure_arn_topic"]
    print("failure_arn_topic:", failure_arn_topic)
    return success_arn_topic, failure_arn_topic
    

def export_dynamo_table_names(v_env):
    global table_name,config_table_name
    table_name = "{}-{}-ddb-gtn-execution-log".format(v_app,v_env)
    config_table_name = "{}-{}-ddb-gtn-data-pipeline-config".format(v_app,v_env)
    print("export_dynamo_table_names executed Successfully..!!")
    print("DynamoDB table_names are:",config_table_name,table_name)
    


def get_aws_paramteres(env):
    v_env=env.lower()
    print("Obtained v_env=",v_env," from the parent job")

    if v_env.lower() not in v_envs_list:
        raise ValueError("The Environment in not CORRECT..!! its is passed as :{} , should be in {}".format(v_env, v_envs_list))

    # Get the AWS region name
    aws_region_name = get_aws_region_name()
    # Get the AWS account ID
    aws_account_id = get_aws_account_id()
    
    export_dynamo_table_names(v_env)
    return aws_account_id, aws_region_name, v_env, v_app



def get_glue_job_run_id(job_name):
    response = glue_client.get_job_runs(JobName=job_name)
    job_run_id = response["JobRuns"][0]["Id"]
    return job_run_id


##def get_running_job_id(job_name):
##    session = boto3.session.Session()
##    glue_client = session.client('glue')
##    try:
##        response = glue_client.get_job_runs(JobName=job_name)
##        for res in response['JobRuns']:
##            print("Job Run id is:"+res.get("Id"))
##            print("status is:"+res.get("JobRunState"))
##            if res.get("JobRunState") == "RUNNING":
##                return res.get("Id")
##        else:
##            return None
##    except ClientError as e:
##        raise Exception("boto3 client error in get_status_of_job_all_runs: {}".format(e))
##    except Exception as e:
##        raise Exception("Unexpected error in get_status_of_job_all_runs: {}".format(e))
##

#####################################################################################################################################

def process_metadata_dict_formation(params_dict):
    current_ts = datetime.datetime.now()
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
        v_lambda_function_name = params_dict['lambda_function_name']
    except Exception:
        v_lambda_function_name = ""

    try:
        v_web_file_size = params_dict['web_file_size']
    except Exception:
        v_web_file_size = ""

    try:
        v_lambda_endtime = params_dict['lambda_endtime']
    except Exception:
        v_lambda_endtime = ""

    try:
        v_src_file_name = params_dict['src_file_name']
    except Exception:
        v_src_file_name = ""

    try:
        v_web_file_size = params_dict['web_file_size']
    except Exception:
        v_web_file_size = ""

    try:
        v_src_file_path = params_dict['src_file_path']
    except Exception:
        v_src_file_path = ""
    try:
        v_lambda_run_status = params_dict['lambda_run_status']
    except Exception:
        v_lambda_run_status = ''
    v_key_val = "{}-{}-{}".format(v_data_source, v_ingestion_subject, current_ts_formatted2)
    print("v_key_val=", v_key_val)

    metadata_initial_insert_dict_formed = {
        "ID-Key": v_key_val,
        "data_source": v_data_source,
        "raw_ingest_start_time": current_ts_formatted,
        "glue_ingest_job_id": v_job_id,
        "glue_ingest_job_run_id": v_job_run_id,
        "ingestion_subject": v_ingestion_subject,
        "lambda_function_name": v_lambda_function_name,
        "src_Filesize": "",
        "src_create_date": "",
        "src_file_name": v_src_file_name,
        "src_file_path": v_src_file_path,
        "raw_data_count": "",
        "raw_column_count": "",
        "raw_file_size": "",
        "raw_folder_Name": "",
        "raw_file_name": "",
        "raw_ingest_end_time": "",
        "raw_ingest_errors": "",
        "is_raw_ingested": "",
        "glue_process_job_id": "",
        "glue_process_job_run_id": "",
        "process_zone_qualitycheck": "",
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
        "lambda_endtime": v_lambda_endtime,
        "lambda_run_status": v_lambda_run_status,
        "lambda_run_error": "",
        "web_records_count": "",
        "web_column_count": "",
        "web_file_size": v_web_file_size,
        "glue_validation_job_name": "",
        "glue_validation_job_runid": "",
        "glue_validation_starttime": "",
        "glue_validation_endtime": "",
        "glue_validation_job_run_status": "",
        "glue_validation_job_run_error": "",
        "s3_file_validation_status": ""
    }
    return metadata_initial_insert_dict_formed, v_key_val, current_ts_formatted


def process_log_insertion(metadata_initial_insert_dict):
    try:
        dynamodb_table = dynamodb.Table(table_name)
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


def process_log_updation(update_info_dict, zone):
    try:
        dynamodb_table = dynamodb.Table(table_name)
    except Exception as e:
        print("process_log_updation: ERROR Captured during boto3 call:{}".format(e))
        raise e

    current_ts = datetime.datetime.now()
    current_ts_formatted2 = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))

    try:
        v_key_val = update_info_dict['ID-Key']
    except Exception:
        raise ValueError("Primary Key data(ID-Key) was not passed into update_info_dict")

    try:
        v_raw_ingest_start_time = update_info_dict['raw_ingest_start_time']
    except Exception:
        raise ValueError("Sort Index Key data (raw_ingest_start_time) was not passed into update_info_dict")
    if zone.lower() == 'sf_glue_validation_raw_end':
        try:
            v_glue_validation_job_name = update_info_dict['glue_validation_job_name']
        except Exception:
            v_glue_validation_job_name = ""
        try:
            v_glue_validation_job_runid = update_info_dict['glue_validation_job_runid']
        except Exception:
            v_glue_validation_job_runid = ""
        try:
            v_glue_validation_starttime = update_info_dict['glue_validation_starttime']
        except Exception:
            v_glue_validation_starttime = ""
        try:
            v_glue_validation_endtime = update_info_dict['glue_validation_endtime']
        except Exception:
            v_glue_validation_endtime = ""
        try:
            v_glue_validation_job_run_status = update_info_dict['glue_validation_job_run_status']
        except Exception:
            v_glue_validation_job_run_status = ""
        try:
            v_glue_validation_job_run_error = update_info_dict['glue_validation_job_run_error']
        except Exception:
            v_glue_validation_job_run_error = ""
        try:
            v_raw_data_count = update_info_dict['raw_data_count']
        except Exception:
            v_raw_data_count = ""
        try:
            v_raw_column_count = update_info_dict['raw_column_count']
        except Exception:
            v_raw_column_count = ""
        try:
            v_raw_file_name = update_info_dict['raw_file_name']
        except Exception:
            v_raw_file_name = ""
        try:
            v_raw_folder_Name = update_info_dict['raw_folder_Name']
        except Exception:
            v_raw_folder_Name = ""
        try:
            v_raw_ingest_end_time = update_info_dict['raw_ingest_end_time']
        except Exception:
            v_raw_ingest_end_time = ""
        try:
            v_raw_ingest_errors = update_info_dict['raw_ingest_errors']
        except Exception:
            v_raw_ingest_errors = ""
        try:
            v_is_raw_ingested = update_info_dict['is_raw_ingested']
        except Exception:
            v_is_raw_ingested = ""
        try:
            v_s3_file_validation_status = update_info_dict['s3_file_validation_status']
        except Exception:
            v_s3_file_validation_status = ""
        try:
            v_raw_file_size = update_info_dict['raw_file_size']
        except Exception:
            v_raw_file_size = ""

        v_UpdateExpression = 'SET glue_validation_job_name = :glue_validation_job_name, glue_validation_job_runid = :glue_validation_job_runid, ' \
                             'glue_validation_starttime = :glue_validation_starttime, glue_validation_endtime = :glue_validation_endtime, ' \
                             'raw_data_count = :raw_data_count, ' \
                             'raw_column_count = :raw_column_count, raw_file_name = :raw_file_name, raw_folder_Name = :raw_folder_Name, ' \
                             'raw_ingest_end_time = :raw_ingest_end_time, raw_ingest_errors = :raw_ingest_errors,  ' \
                             'is_raw_ingested = :is_raw_ingested, s3_file_validation_status = :s3_file_validation_status, ' \
                             'glue_validation_job_run_status = :glue_validation_job_run_status, glue_validation_job_run_error = ' \
                             ':glue_validation_job_run_error , raw_file_size = :raw_file_size'

        v_ExpressionAttributeValues = {':glue_validation_job_name': v_glue_validation_job_name,
                                       ':glue_validation_job_runid': v_glue_validation_job_runid,
                                       ':glue_validation_starttime': v_glue_validation_starttime,
                                       ':glue_validation_endtime': v_glue_validation_endtime,
                                       ':raw_data_count': v_raw_data_count, ':raw_column_count': v_raw_column_count,
                                       ':raw_file_name': v_raw_file_name,
                                       ':raw_folder_Name': v_raw_folder_Name, ':raw_ingest_end_time': v_raw_ingest_end_time,
                                       ':raw_ingest_errors': v_raw_ingest_errors, ':is_raw_ingested': v_is_raw_ingested,
                                       ':s3_file_validation_status': v_s3_file_validation_status,
                                       ':glue_validation_job_run_status': v_glue_validation_job_run_status,
                                       ':glue_validation_job_run_error': v_glue_validation_job_run_error,
                                       ':raw_file_size': v_raw_file_size,
                                       }

    if zone.lower() == 'lambda_raw_end':
        try:
            v_lambda_run_status = update_info_dict['lambda_run_status']
        except Exception:
            v_lambda_run_status = ""
        try:
            v_lambda_run_error = update_info_dict['lambda_run_error']
        except Exception:
            v_lambda_run_error = ""
        try:
            v_web_records_count = update_info_dict['web_records_count']
        except Exception:
            v_web_records_count = ""
        try:
            v_web_column_count = update_info_dict['web_column_count']
        except Exception:
            v_web_column_count = ""
        try:
            v_lambda_endtime = update_info_dict['lambda_endtime']
        except Exception:
            v_lambda_endtime = ""
        try:
            v_src_file_path = update_info_dict['src_file_path']
        except Exception:
            v_src_file_path = ""

        try:
            v_src_file_name = update_info_dict['src_file_name']
        except Exception:
            v_src_file_name = ""

        v_UpdateExpression = 'SET lambda_run_status = :lambda_run_status, lambda_run_error = :lambda_run_error ,web_records_count ' \
                             '=:web_records_count ,web_column_count=:web_column_count , lambda_endtime=:lambda_endtime, ' \
                             'src_file_path=:src_file_path, src_file_name=:src_file_name'
        v_ExpressionAttributeValues = {':lambda_run_status': v_lambda_run_status, ':lambda_run_error': v_lambda_run_error,
                                       ':web_records_count': v_web_records_count, ':web_column_count': v_web_column_count,
                                       ':lambda_endtime': v_lambda_endtime,
                                       ':src_file_path': v_src_file_path,
                                       ':src_file_name': v_src_file_name
                                       }

    if zone.lower() == 'raw_end':
        try:
            v_raw_folder_name = update_info_dict['raw_folder_Name']
        except Exception:
            v_raw_folder_name = ""

        try:
            v_raw_ingest_errors = update_info_dict['raw_ingest_errors']
        except Exception:
            v_raw_ingest_errors = ""

        try:
            v_raw_data_count = update_info_dict['raw_data_count']
        except Exception:
            v_raw_data_count = ""

        try:
            v_src_file_path = update_info_dict['src_file_path']
        except Exception:
            v_src_file_path = ""
            
        try:
            v_src_file_name = update_info_dict['src_file_name']
        except Exception:
            v_src_file_name = ""
            
        try:
            v_src_filesize = update_info_dict['src_Filesize']
        except Exception:
            v_src_filesize = ""

        try:
            v_src_create_date = update_info_dict['src_create_date']
        except Exception:
            v_src_create_date = ""
            
            
        if v_raw_ingest_errors == "":
            v_is_raw_ingested = "Yes"
        else:
            v_is_raw_ingested = ""

        v_ingest_end_time = current_ts_formatted2

        v_UpdateExpression = 'SET is_raw_ingested = :is_raw_ingested, ingest_end_time = :ingest_end_time ,raw_folder_Name =:raw_folder_Name ,raw_ingest_errors=:raw_ingest_errors , raw_data_count=:raw_data_count , src_file_path=:src_file_path , src_file_name=:src_file_name ,src_Filesize=:src_Filesize ,src_create_date=:src_create_date'
        v_ExpressionAttributeValues = {':is_raw_ingested': v_is_raw_ingested, ':ingest_end_time': v_ingest_end_time,
                                       ':raw_folder_Name': v_raw_folder_name, ':raw_ingest_errors': v_raw_ingest_errors,
                                       ':raw_data_count': v_raw_data_count, 
                                       ':src_file_path': v_src_file_path, ':src_file_name': v_src_file_name,':src_Filesize': v_src_filesize,':src_create_date': v_src_create_date
                                       }

    if zone.lower() == 'process_end':
        try:
            v_process_folder_name = update_info_dict['process_folder_name']
        except Exception:
            v_process_folder_name = ""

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

        v_UpdateExpression = 'SET is_process_ingested = :is_process_ingested,process_folder_name =:process_folder_name ,process_error=:process_error ,process_data_count=:process_data_count,process_start_time=:process_start_time ,process_end_time=:process_end_time ,glue_process_job_id=:glue_process_job_id ,glue_process_job_run_id=:glue_process_job_run_id'
        v_ExpressionAttributeValues = {':is_process_ingested': is_process_ingested, ':process_folder_name': v_process_folder_name,
                                       ':process_error': v_process_error,
                                       ':process_data_count': v_process_data_count, ':process_start_time': v_process_start_time,
                                       ':process_end_time': v_process_end_time,
                                       ':glue_process_job_id': v_glue_process_job_id, ':glue_process_job_run_id': v_glue_process_job_run_id
                                       }

    ##if zone.lower() == 'process_start':
    ##    v_process_start_time=current_ts_formatted2
    ##
    ##    v_UpdateExpression='SET process_start_time = :process_start_time'
    ##    v_ExpressionAttributeValues={':process_start_time': v_process_start_time}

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

        v_UpdateExpression = 'SET is_rds_ingested = :is_rds_ingested, rds_error=:rds_error , rds_data_count=:rds_data_count, rds_end_time=:rds_end_time , rds_target_table=:rds_target_table , rds_start_time=:rds_start_time ,glue_rds_job_id=:glue_rds_job_id ,glue_rds_job_run_id=:glue_rds_job_run_id'
        v_ExpressionAttributeValues = {':is_rds_ingested': is_rds_ingested, ':rds_error': v_rds_error,
                                       ':rds_data_count': v_rds_data_count, ':rds_end_time': v_process_end_time,
                                       ':rds_target_table': v_rds_target_table,
                                       ':rds_start_time': v_rds_start_time, ':glue_rds_job_id': v_glue_rds_job_id,
                                       ':glue_rds_job_run_id': v_glue_rds_job_run_id
                                       }

    # if zone.lower() == 'rds_start':
    #    v_process_start_time=current_ts_formatted2
    #
    #    v_UpdateExpression='SET rds_start_time = :rds_start_time'
    #    v_ExpressionAttributeValues={':rds_start_time': v_process_start_time}
    #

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
        dynamodb_table = dynamodb.Table(table_name)
    except Exception as e:
        print("scan_process_log: ERROR Captured during boto3 call:{}".format(e))
        raise e

    v_is_raw_ingested_column = 'is_raw_ingested'
    v_is_process_ingested_column = 'is_process_ingested'
    v_is_rds_ingested_column = 'is_rds_ingested'

    if v_process.lower() in ['raw2rds']:
        fe = Key('ID-Key').begins_with(v_key_val_pattern) & Attr('{}'.format(v_is_raw_ingested_column)).eq('Yes') & Attr(
            '{}'.format(v_is_rds_ingested_column)).eq('')
        pe = "raw_ingest_start_time , #IK ,raw_folder_Name, raw_file_name, src_create_date"
    elif v_process.lower() in ['process2rds']:
        fe = Key('ID-Key').begins_with(v_key_val_pattern) & Attr('{}'.format(v_is_raw_ingested_column)).eq('Yes') & Attr(
            '{}'.format(v_is_process_ingested_column)).eq('Yes') & Attr('{}'.format(v_is_rds_ingested_column)).eq('')
        pe = "raw_ingest_start_time , #IK ,process_folder_name, process_file_name, raw_file_name, src_create_date"
    elif v_process.lower() in ['raw2process']:
        fe = Key('ID-Key').begins_with(v_key_val_pattern) & Attr('{}'.format(v_is_raw_ingested_column)).eq('Yes') & Attr(
            '{}'.format(v_is_process_ingested_column)).eq('')
        pe = "raw_ingest_start_time , #IK ,raw_folder_Name, raw_file_name, src_create_date"
    elif v_process.lower() in ['sf_automation_validation']:
        fe = Key('ID-Key').begins_with(v_key_val_pattern) & Attr('is_raw_ingested').eq('') & \
             Attr('lambda_run_status').eq('Completed') & Attr('lambda_run_error').eq('')
        pe = "raw_ingest_start_time , #IK , web_column_count , web_records_count, web_file_size, src_file_path, src_file_name"
    else:
        raise ValueError("scan_process_log: v_process={} is un-Supported yet".format(v_process))

    ##pe = "raw_ingest_start_time, is_raw_ingested ,ingest_end_time , #IK"
    # pe = "raw_ingest_start_time , #IK ,raw_folder_Name, raw_file_name"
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
        raise RuntimeError("scan_process_log: ERROR in data scan initial section, as response_code is not Equal to 200 ")

    data = response['Items']
    print("From INITIAL Phase of Pagination ,Number of records:", len(data))

    while 'LastEvaluatedKey' in response:
        response = dynamodb_table.scan(ExclusiveStartKey=response['LastEvaluatedKey'],
                                       FilterExpression=fe,
                                       ProjectionExpression=pe,
                                       ExpressionAttributeNames=ean
                                       )

        response_code = response['ResponseMetadata']['HTTPStatusCode']
        print("response_code:", response_code)
        if response_code != 200:
            raise RuntimeError("scan_process_log: ERROR in data scan in PAGINATION Section, as response_code is not Equal to 200 ")

        print("Current Phase of Pagination ,Number of records:", len(response['Items']))
        data.extend(response['Items'])

    records = data  # response['Items']
    print("records:", records)
    print("After FULL Phase of Pagination ,Number of records:", len(records))

    ##records_keys=[]
    ##for i in range(0,len(records)):
    ##    rec_key=records[i]['ID-Key']
    ##    print("rec_key=",rec_key)
    ##    v_raw_ingest_start_time=records[i]['raw_ingest_start_time']
    ##    print("v_raw_ingest_start_time=",v_raw_ingest_start_time)
    ##    records_keys.append([rec_key,v_raw_ingest_start_time])
    ##
    return response_code, records


def scan_dynamo_config_by_key(v_key_val):
    try:
        dynamodb_table = dynamodb.Table(config_table_name)
    except Exception as e:
        print("scan_process_log: ERROR Captured during boto3 call:{}".format(e))
        raise e

    fe = Key('ID-Key').eq(v_key_val) & Attr('isactive').eq(
        'Y')  ##& Attr('is_raw_ingested').eq('Yes') & Attr('{}'.format(v_extra_filter_column)).eq('')
    ##pe = "raw_ingest_start_time, is_raw_ingested ,ingest_end_time , #IK"
    pe = "raw_ingest_start_time , #IK"
    # Expression Attribute Names for Projection Expression only.
    ean = {'#IK': 'ID-Key'}  # aliases for reserved keywords

    try:
        response = dynamodb_table.scan(
            FilterExpression=fe
            # ProjectionExpression=pe,
            # ExpressionAttributeNames=ean
        )
    except Exception as e:
        print("get_dynamo_config_by_key: ERROR Captured during actual data scan by Key:{}".format(e))
        raise e

    return response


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
        raise RuntimeError("put_item_into_metadata_config_table: ERROR in data scan, as response_code is not Equal to 200 ")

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
        for tab in [table_name, config_table_name]:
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
                    raise RuntimeError("ERROR which is something other than: Requested resource not found drop_dynamodb_tables: ERROR: {}".format(e))
    except Exception as e:
        raise RuntimeError("ERROR execution of drop_dynamodb_tables: ERROR: {}".format(e))


def create_gtn_execution_log_table(dyn_resource=None):
    """
    Creates a DynamoDB table.

    :param dyn_resource: Either a Boto3 or DAX resource.
    :return: The newly created table.
    """
    if dyn_resource is None:
        dyn_resource = boto3.resource('dynamodb')

    params = {
        'TableName': table_name,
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
    print(f"Creating {table_name}...")
    try:
        table = dyn_resource.create_table(**params)
        table.wait_until_exists()
        print("{} table Got Created..!!".format(table_name))
    except Exception as e:
        if 'table already exists' in str(e).lower():
            print("{} table already exists".format(table_name))
        else:
            raise RuntimeError("ERROR execution of create_gtn_execution_log_table: ERROR: {}".format(e))


#        'ProvisionedThroughput': {
#            'ReadCapacityUnits': 5,
#            'WriteCapacityUnits': 5
#        }

def create_gtn_metadata_config_table(dyn_resource=None):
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
            raise RuntimeError("ERROR execution of create_gtn_metadata_config_table: ERROR: {}".format(e))


# def get_secret_old(secret_name,region_name):
#    # Create a Secrets Manager client
#    session = boto3.session.Session()
#    client = session.client(
#        service_name='secretsmanager',
#        region_name=region_name
#    )
#    try:
#        get_secret_value_response = client.get_secret_value(
#            SecretId=secret_name
#        )
#    except ClientError as e:
#        # For a list of exceptions thrown, see
#        # https://docs.aws.amazon.com/secretsmanager/latest/apireference/API_GetSecretValue.html
#        raise e
#
#    # Decrypts secret using the associated KMS key.
#    secret = get_secret_value_response['SecretString']
#    config = json.loads(secret)
#    url = config['url']
#    ##url="jdbc:oracle:thin:@//modeln-rodb.cloud.modeln.com:4045/LFSCNSTG"
#    driver_class=config['driver_class']
#    ##driver_class="oracle.jdbc.driver.OracleDriver"
#    username = config['username']
#    password = config['password']
#    return username,password,url,driver_class

def get_secret(secret_name, region_name):
    # Create a Secrets Manager client
    session = boto3.session.Session()
    client = session.client(
        service_name='secretsmanager',
        region_name=region_name
    )
    try:
        get_secret_value_response = client.get_secret_value(
            SecretId=secret_name
        )
    except ClientError as e:
        # For a list of exceptions thrown, see
        # https://docs.aws.amazon.com/secretsmanager/latest/apireference/API_GetSecretValue.html
        raise e

    # Decrypts secret using the associated KMS key.
    secret = get_secret_value_response['SecretString']
    config = json.loads(secret)

    database_type = config['engine'].lower()
    host = config['host']
    port = config['port']
    dbname = config['dbname']

    # url = config['url']
    ###url="jdbc:oracle:thin:@//modeln-rodb.cloud.modeln.com:4045/LFSCNSTG"
    if database_type == 'oracle':
        #url = f"jdbc:oracle:thin:@//{host}:{port}/{dbname}"
        url = config['jdbc_url']
    elif database_type == 'postgres':
        url = f"jdbc:postgresql://{host}:{port}/{dbname}"
    else:
        url = f"jdbc:{database_type}://{host}:{port}/{dbname}"

    driver_class = config['driver_class']
    ###driver_class="oracle.jdbc.driver.OracleDriver"
    username = config['username']
    password = config['password']
    return username, password, url, driver_class


# secret_name="lfs-nonprod-jde-oracle"
# secret_name="lfs-nonprod-modeln-oracle"
# secret_name="lfs-nonprod-aurora-postgress-gtn_app_user"
# region_name="us-east-1"
# get_secret(secret_name,region_name)

def get_start_month(present_month, quantity):
    if quantity > 12:
        quantity = quantity % 12
    start_month = int(present_month) - quantity
    return str(start_month).rjust(2, '0') if start_month >= 1 else str(12 + start_month).rjust(2, '0')


def get_incremental_fetch_variables(process_key, incremental_fetch_expr):
    variables_dict = {}  # 'v_start_range_fy': "",'v_end_range_fy':"" ,'v_start_range_month':"",'v_end_range_month':"",'v_start_ADJITM_DT_START':"",'v_end_ADJITM_DT_START':""}
    quantity = int(incremental_fetch_expr.split("_")[0])
    unit = incremental_fetch_expr.split("_")[1]
    print(quantity, unit)
    import datetime
    current_ts = datetime.datetime.now()
    if process_key.lower() == 'jde-gross_trade_sales_report-raw_load':
        present_month = current_ts.strftime('%m')
        present_year = current_ts.strftime('%y')
        # present_month='06'
        # present_year='24'
        if unit.upper() == 'YEARS':
            v_start_range_fy = str(int(present_year) - quantity).rjust(2, '0')
            v_end_range_fy = present_year.rjust(2, '0')
            v_start_range_month = present_month.rjust(2, '0')
            v_end_range_month = v_start_range_month
        elif unit.upper() == 'MONTHS':
            offset = ((quantity - int(present_month)) // 12) + 1
            v_start_range_fy = str(int(present_year) - offset).rjust(2, '0')
            v_end_range_fy = str(present_year).rjust(2, '0')
            v_start_range_month = get_start_month(present_month, quantity)
            v_end_range_month = present_month.rjust(2, '0')
        else:
            raise ValueError(
                "get_incremental_fetch_variables: unit is incorrectly defined in metadata please correct it. It would be either YEARS/MONTHS")
        variables_dict = {'v_start_range_fy': v_start_range_fy, 'v_end_range_fy': v_end_range_fy, 'v_start_range_month': v_start_range_month,
                          'v_end_range_month': v_end_range_month}
    elif process_key.lower() in ['modeln-pharmacy_report-raw_load', 'modeln-managed_care_report-raw_load', 'modeln-adjitem-raw_load',
                                 'modeln-mco_report_build-rds_load','jde-integrichain_852_report-raw_load','jde-navlin_eversana_rebates-raw_load']:
        if unit.upper() == 'YEARS':
            v_start_ADJITM_DT_START = datetime.date.today() - datetime.timedelta(quantity * 12 * 30)
            v_end_ADJITM_DT_START = datetime.date.today() + datetime.timedelta(1)
        elif unit.upper() == 'MONTHS':
            v_start_ADJITM_DT_START = datetime.date.today() - datetime.timedelta(quantity * 30)
            v_end_ADJITM_DT_START = datetime.date.today() + datetime.timedelta(1)
        else:
            raise ValueError(
                "get_incremental_fetch_variables:1 unit is incorrectly defined in metadata please correct it. It would be either YEARS/MONTHS")
        variables_dict = {'v_start_ADJITM_DT_START': v_start_ADJITM_DT_START, 'v_end_ADJITM_DT_START': v_end_ADJITM_DT_START}
        
    elif process_key.lower().startswith("citrix_bd_rep_"):
        if unit.upper() == 'YEARS':
            v_start_DATE = datetime.date.today() - datetime.timedelta(quantity * 12 * 30)
            v_start_YEAR = v_start_DATE.year
            v_start_MONTH = v_start_DATE.month
        elif unit.upper() == 'MONTHS':
            v_start_DATE = datetime.date.today() - datetime.timedelta(quantity * 30)
            v_start_YEAR = v_start_DATE.year
            v_start_MONTH = v_start_DATE.month
        else:
            raise ValueError(
                "get_incremental_fetch_variables:1 unit is incorrectly defined in metadata please correct it. It would be either YEARS/MONTHS")
        variables_dict = {'v_start_YEAR': v_start_YEAR, 'v_start_MONTH': v_start_MONTH}
    else:
        raise ValueError(
            "get_incremental_fetch_variables:else Block:Incremental logic is Not configured yet..for process_key={} !!".format(process_key))
    return variables_dict


def get_s3_folders_files_list(raw_data_s3_location):
    s3_client = boto3.client('s3')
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


def get_new_s3_folders_files_list(raw_data_s3_location, bookmark_s3_location):
    new_s3_folders_files_list = []
    s3_client = boto3.client('s3')
    raw_bucket_name = raw_data_s3_location.split("s3://")[1].split("/")[0]
    s3_prefix = raw_data_s3_location.split("s3://")[1].split(raw_bucket_name + "/")[1]

    response = s3_client.list_objects_v2(Bucket=raw_bucket_name, Prefix=s3_prefix)
    # print("response=",response)
    response_code = response['ResponseMetadata']['HTTPStatusCode']
    print("response_code:", response_code)
    if response_code != 200:
        raise RuntimeError("get_new_s3_folders_files_list: ERROR in s3 list objects, as response_code is not Equal to 200")

    contents = response['Contents']
    keys = []
    for content in contents:
        if content['Key'].split(".")[-1].lower() in ['csv', 'xls', '.xlsx']:
            keys.append("s3://" + raw_bucket_name + "/" + content['Key'])
    print("keys:", keys)
    print("Number of keys:", len(keys))

    bookmark_s3_bucket_name = bookmark_s3_location.split("s3://")[1].split("/")[0]
    print("bookmark_s3_bucket_name=", bookmark_s3_bucket_name)
    bookmark_s3_prefix = bookmark_s3_location.split("s3://")[1].split(bookmark_s3_bucket_name + "/")[1]
    print("bookmark_s3_prefix=", bookmark_s3_prefix)

    response2 = s3_client.list_objects_v2(Bucket=bookmark_s3_bucket_name, Prefix=bookmark_s3_prefix)
    response2_code = response2['ResponseMetadata']['HTTPStatusCode']
    print("response2_code:", response2_code)
    if response2_code != 200:
        raise RuntimeError("get_new_s3_folders_files_list: ERROR in bookmark_s3_prefix list objects, as response2_code is not Equal to 200")

    try:
        contents2 = response2['Contents']
    except Exception:
        contents2 = []

    bookmark_keys = []
    for content2 in contents2:
        if content2['Key'].split(".")[-1].lower() == 'txt':
            data = s3_client.get_object(Bucket=bookmark_s3_bucket_name, Key=content2['Key'])
            data_x = data['Body'].read().decode("utf-8")
            print("data_x in UTF-8:", data_x)
            for e in data_x.split("\n"):
                if e != "":
                    bookmark_keys.append(e)

    print("bookmark_keys:", bookmark_keys)
    print("Number of bookmark_keys:", len(bookmark_keys))

    new_s3_folders_files_list = list(set(keys) - set(bookmark_keys))
    print("new_s3_folders_files_list:", new_s3_folders_files_list)
    return new_s3_folders_files_list


def write_new_s3_folders_files_list(bookmark_s3_location, new_s3_folders_files_list):
    s3_client = boto3.client("s3")

    bookmark_s3_bucket_name = bookmark_s3_location.split("s3://")[1].split("/")[0]
    print("bookmark_s3_bucket_name=", bookmark_s3_bucket_name)
    bookmark_s3_prefix = bookmark_s3_location.split("s3://")[1].split(bookmark_s3_bucket_name + "/")[1]
    print("bookmark_s3_prefix=", bookmark_s3_prefix)
    identifier = bookmark_s3_prefix.split("/")[-2]

    current_ts = datetime.datetime.now()
    current_ts_formatted2 = str(current_ts.strftime('%Y%m%d%H%M%S'))
    print("current_ts_formatted2=", current_ts_formatted2)

    file_name = bookmark_s3_prefix + "bkm_{}_{}.txt".format(identifier, current_ts_formatted2)
    output_sentences = ""
    for e in new_s3_folders_files_list:
        output_sentences = output_sentences + e + "\n"

    print("output_sentences:", output_sentences)
    data_bytes = output_sentences.encode()
    print("data_bytes:", data_bytes)

    response = s3_client.put_object(
        Body=data_bytes,
        Key=file_name,
        Bucket=bookmark_s3_bucket_name,
    )
    print("response=", response)
    response_code = response['ResponseMetadata']['HTTPStatusCode']
    print("response_code:", response_code)
    if response_code != 200:
        raise RuntimeError("write_new_s3_folders_files_list: ERROR in bookmark_s3_prefix list objects, as response_code is not Equal to 200")

    return response


def get_next_month(year_portion, month_portion):
    next_month = int(month_portion) + 1
    if len(str(next_month)) == 1:
        next_month = '0{}'.format(next_month)
    if next_month == 13:
        next_month = '01'
        year_portion = str(int(year_portion) + 1)
    return year_portion, next_month


def get_json_data_from_s3(json_file_with_full_path):
    s3 = boto3.resource('s3')
    bucket_name = json_file_with_full_path.split("s3://")[1].split("/")[0]
    key_with_prefix = json_file_with_full_path.split("s3://")[1].split(bucket_name + "/")[1]
    print("bucket_name=", bucket_name)
    print("key_with_prefix=", key_with_prefix)
    try:
        content_object = s3.Object(bucket_name, key_with_prefix)
        file_content = content_object.get()['Body'].read().decode('utf-8')
        json_content = json.loads(file_content)
    except Exception as e:
        raise RuntimeError("ERROR in get_json_data_from_s3 module, Error Details:{}".format(e))
    print("json_content", json_content)
    return json_content


def write_file_to_s3(output_bucket_name, output_file_name, output_file_content):
    # Initialize the S3 client
    s3 = boto3.client('s3')

    # Upload the JSON data to S3
    response = s3.put_object(Bucket=output_bucket_name, Key=output_file_name, Body=output_file_content)

    # Parsing Response
    print("response=", response)
    response_code = response['ResponseMetadata']['HTTPStatusCode']
    print("response_code:", response_code)
    if response_code != 200:
        raise RuntimeError("write_file_to_s3: ERROR in data write as file onto s3, as response_code is not Equal to 200")

    return response_code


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

def message_content_success(v_env,log_dynamodb_items_dict, action, layer_type='WORKFLOW'):
    info_type = action

    success_arn_topic, failure_arn_topic = get_sns_topic_details(v_topic_name_pattern,v_env,v_app)
    print("message_content: SNS Topics in use are:",success_arn_topic, failure_arn_topic)
    
    try:
        glue_wf_name = log_dynamodb_items_dict['glue_wf_name']
        error_msg = 'NA'

        Subject, msg_map = email_msg_content(log_dynamodb_items_dict, glue_wf_name, layer_type, error_msg,v_env, info_type)

        publishEmailNotification(json.dumps(msg_map, indent=4), Subject, success_arn_topic)
        email_notification = "Success"
    except Exception as e:
        # print(e)
        print('Error getting for mail notification process, ERROR: {}'.format(e))
        raise e
    return email_notification


def message_content(log_dynamodb_items_dict, error_msg, layer_type,v_env):
    info_type = 'FAILURE'    
    success_arn_topic, failure_arn_topic = get_sns_topic_details(v_topic_name_pattern,v_env,v_app)
    print("message_content: SNS Topics in use are:",success_arn_topic, failure_arn_topic)
    
    try:
        if layer_type in ['RAW', 'DB_RAW']:
            job_name = log_dynamodb_items_dict['glue_ingest_job_id']
        elif layer_type == 'PROCESS':
            job_name = log_dynamodb_items_dict['glue_process_job_id']
        elif layer_type in ['RDS_LOAD', 'RDS_PROC_CALL']:
            job_name = log_dynamodb_items_dict['glue_rds_job_id']
        else:
            job_name = log_dynamodb_items_dict['glue_job_id']

        if 'WARNING' in error_msg.upper():
            info_type = 'WARNING'

        Subject, msg_map = email_msg_content(log_dynamodb_items_dict, job_name, layer_type, error_msg, v_env ,info_type)
        publishEmailNotification(json.dumps(msg_map, indent=4), Subject, failure_arn_topic)
        email_notification = "Success"
    except Exception as e:
        # print(e)
        print('Error getting for mail notification process, ERROR: {}'.format(e))
        raise e
    return email_notification


def publishEmailNotification(msg, sub, targetArn):
    try:
        # print("publishEmailNotification: sub:",sub)
        # print("publishEmailNotification: msg:",msg)
        # print("publishEmailNotification: targetArn:",targetArn)
        response = sns_client.publish(
            TargetArn=targetArn,
            Message=msg,
            Subject=sub[0:100]  # SNS works max 100 characters
        )
    except Exception as e:
        # print(e)
        print('publishEmailNotification: Error Publishing messages onto SNS topic , ERROR: {}'.format(e))
        raise e
    return response


def email_msg_content(log_dynamodb_items_dict, glue_job_id, layer_type, error_msg,v_env, info_type='FAILURE'):
    if layer_type in ['RAW', 'DB_RAW'] or layer_type == 'PRE-VALID':
        subject = "{} ,ENV:{} ,Raw Ingestion: {}".format(info_type, v_env, glue_job_id)
    elif layer_type == 'PROCESS' or layer_type == 'PRE-VALID':
        subject = "{} ,ENV:{} ,Process Execution: {}".format(info_type, v_env, glue_job_id)
    elif layer_type in ['RDS_LOAD', 'RDS_PROC_CALL'] or layer_type == 'PRE-VALID':
        subject = "{} ,ENV:{} ,RDS Execution: {}".format(info_type, v_env, glue_job_id)
    elif layer_type == 'WORKFLOW':
        subject = "{} ,ENV:{} ,WORKFLOW Execution: {}".format(info_type, v_env, glue_job_id)
    else:
        subject = "{} ,ENV:{} ,Other Process: {}".format(info_type, v_env, glue_job_id)

    msg_body = email_msg_body(layer_type, log_dynamodb_items_dict, error_msg,v_env)
    return subject, msg_body


def email_msg_body(layer_type, log_dynamodb_items_dict, error_msg,v_env):
    msg = ''

    try:
        key_id = log_dynamodb_items_dict['id_key']
    except Exception:
        key_id = "NA"

    try:
        glue_wf_name = log_dynamodb_items_dict['glue_wf_name']
    except Exception:
        glue_wf_name = "NA"

    if layer_type == 'RAW' and len(log_dynamodb_items_dict) > 0:
        glue_ingest_job_run_id, src_file_name = log_dynamodb_items_dict['glue_ingest_job_run_id'], log_dynamodb_items_dict['src_file_name']
        msg = {
            'ENV': v_env,
            'ID-Key': key_id,
            'glue_ingest_job_run_id': glue_ingest_job_run_id,
            'src_file_name': src_file_name,
            'glue_wf_name': glue_wf_name,
            'error_msg': error_msg
        }

    elif layer_type == 'DB_RAW' and len(log_dynamodb_items_dict) > 0:
        glue_ingest_job_run_id, app_name, incremental_fetch_expr, current_query_being_run, raw_ingestion_output_path = log_dynamodb_items_dict[
                                                                                                                           'glue_ingest_job_run_id'], \
                                                                                                                       log_dynamodb_items_dict[
                                                                                                                           'app_name'], \
                                                                                                                       log_dynamodb_items_dict[
                                                                                                                           'incremental_fetch_expr'], \
                                                                                                                       log_dynamodb_items_dict[
                                                                                                                           'current_query_being_run'], \
                                                                                                                       log_dynamodb_items_dict[
                                                                                                                           'raw_ingestion_output_path']

        msg = {
            'ENV': v_env,
            'ID-Key': key_id,
            'glue_ingest_job_run_id': glue_ingest_job_run_id,
            'app_name': app_name,
            'raw_ingestion_output_path': raw_ingestion_output_path,
            'incremental_fetch_expr': incremental_fetch_expr,
            'current_query_being_run': current_query_being_run,
            'glue_wf_name': glue_wf_name,
            'error_msg': error_msg
        }

    elif layer_type == 'PROCESS' and len(log_dynamodb_items_dict) > 0:
        glue_process_job_run_id, process_file_name, expected_schema, incoming_schema, src_file_name = log_dynamodb_items_dict[
                                                                                                          'glue_process_job_run_id'], \
                                                                                                      log_dynamodb_items_dict['process_file_name'], \
                                                                                                      log_dynamodb_items_dict['expected_schema'], \
                                                                                                      log_dynamodb_items_dict['incoming_schema'], \
                                                                                                      log_dynamodb_items_dict['src_file_name']

        msg = {
            'ENV': v_env,
            'ID-Key': key_id,
            'glue_process_job_run_id': glue_process_job_run_id,
            'process_file_name': process_file_name,
            'src_file_name': src_file_name,
            'Expected_Schema': expected_schema,
            'Incoming_Schema': incoming_schema,
            'glue_wf_name': glue_wf_name,
            'error_msg': error_msg
        }

    elif layer_type == 'RDS_LOAD' and len(log_dynamodb_items_dict) > 0:
        glue_rds_job_run_id, input_data_path, rds_schema, target_table_name = log_dynamodb_items_dict['glue_rds_job_run_id'], log_dynamodb_items_dict[
            'input_data_path'], log_dynamodb_items_dict['rds_schema'], log_dynamodb_items_dict['target_table_name']

        msg = {
            'ENV': v_env,
            'ID-Key': key_id,
            'glue_rds_job_run_id': glue_rds_job_run_id,
            'input_data_path': input_data_path,
            'rds_schema': rds_schema,
            'target_table_name': target_table_name,
            'glue_wf_name': glue_wf_name,
            'error_msg': error_msg
        }

    elif layer_type == 'RDS_PROC_CALL' and len(log_dynamodb_items_dict) > 0:
        glue_rds_job_run_id, procedure_to_call, target_table_name = log_dynamodb_items_dict['glue_rds_job_run_id'], log_dynamodb_items_dict[
            'procedure_to_call'], log_dynamodb_items_dict['target_table_name']

        msg = {
            'ENV': v_env,
            'ID-Key': key_id,
            'glue_rds_job_run_id': glue_rds_job_run_id,
            'procedure_to_call': procedure_to_call,
            'target_table_name': target_table_name,
            'glue_wf_name': glue_wf_name,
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


def glue_validation_sns_notification(sns_dict, sns_status,v_env):
    subject = "{SNS_STATUS}, ENV:{V_ENV}, SOURCE:{V_SOURCE}, " \
              "GLUE JOB NAME: {GLUE_JOB_NAME}".format(SNS_STATUS=sns_status.upper(),
                                                      V_ENV=v_env.upper(), V_SOURCE=sns_dict['portal_name'].upper(),
                                                      GLUE_JOB_NAME=sns_dict['glue_job_name'].upper())

    success_arn_topic, failure_arn_topic = get_sns_topic_details(v_topic_name_pattern,v_env,v_app)
    print("message_content:SNS Topics in use are:",success_arn_topic, failure_arn_topic)
    
    if sns_status.lower() == 'success':
        message = {
            'ENV': v_env,
            'ID-Key': sns_dict['key_id'],
            'glue_job_name': sns_dict['glue_job_name'],
            'glue_job_run_id': sns_dict['glue_job_run_id'],
            'error_msg': sns_dict['sns_error_msg'],
            'summary': sns_dict['summary']
        }

        # publishEmailNotification(msg=json.dumps(message, indent=4), sub=subject, targetArn=success_arn_topic)

    elif sns_status.lower() == 'failed':
        message = {
            'ENV': v_env,
            'ID-Key': sns_dict['key_id'],
            'glue_job_name': sns_dict['glue_job_name'],
            'glue_job_run_id': sns_dict['glue_job_run_id'],
            'error_msg': sns_dict['sns_error_msg']
        }

        publishEmailNotification(msg=json.dumps(message, indent=4), sub=subject, targetArn=failure_arn_topic)

################################################# Standalone TESTINGs ####################################################################################


# if __name__ == '__main__':
#    create_gtn_metadata_config_table()
#    print(f"Created gtn_metadata_config table.")
#    create_gtn_execution_log_table()
#    print(f"Created gtn_execution_log table.")

#####################################################################################################################################


##raw_data_s3_location="s3://lfs-lh-dev-raw-us-east-1-711121657991/integrichain/tb_852_finances_weekly_table/"
##bookmark_s3_location="s3://lfs-lh-dev-pro-us-east-1-711121657991/bookmarks/integrichain/tb_852_finances_weekly_table/"
##new_s3_folders_files_list=get_new_s3_folders_files_list(raw_data_s3_location,bookmark_s3_location)
##print("new_s3_folders_files_list=",new_s3_folders_files_list)
##if new_s3_folders_files_list != []:
##    response = write_new_s3_folders_files_list(bookmark_s3_location,new_s3_folders_files_list)
##else:
##    print("Empty new_s3_folders_files_list, hence Bookmark was not updated..!!")
##

#####################################################################################################################################

##process_key='jde-gross_trade_sales_report'
##process_key='modeln-managed_care_report'
##incremental_fetch_expr='3_MONTHS'
###incremental_fetch_expr='3_YEARS'
##variables_dict=get_incremental_fetch_variables(process_key,incremental_fetch_expr)
##
##
##try: v_start_range_fy = variables_dict['v_start_range_fy']
##except Exception: v_start_range_fy=""
##
##try: v_end_range_fy = variables_dict['v_end_range_fy']
##except Exception: v_end_range_fy=""
##
##try: v_start_range_month = variables_dict['v_start_range_month']
##except Exception: v_start_range_month=""
##
##try: v_end_range_month = variables_dict['v_end_range_month']
##except Exception: v_end_range_month=""
##
##try: v_start_ADJITM_DT_START = variables_dict['v_start_ADJITM_DT_START']
##except Exception: v_start_ADJITM_DT_START=""
##
##try: v_end_ADJITM_DT_START = variables_dict['v_end_ADJITM_DT_START']
##except Exception: v_end_ADJITM_DT_START=""
##
##print(v_start_range_fy,v_end_range_fy)
##print(v_start_range_month,v_end_range_month)
##print(v_start_ADJITM_DT_START,v_end_ADJITM_DT_START)


#####################################################################################################################################

##v_data_source="modeln_test"
##v_ingestion_subject="pharmacy_report"
##
##job_id ='jr_xyz'
##print("JOB_ID=",job_id)
##job_run_id = 'jr_xyz_r1'
##print("JOB_RUN_ID=",job_run_id)
##
##params_dict={'data_source': v_data_source,'ingestion_subject': v_ingestion_subject,'job_id': job_id,'job_run_id': job_run_id}
##
##metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time = process_metadata_dict_formation(params_dict)
##print("1: ",metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time)
##
##response_code = process_log_insertion(metadata_initial_insert_dict_formed)
##print("2: ",response_code)
##
##v_zone='raw'
##update_info_dict={'ID-Key':v_key_val,'raw_ingest_start_time':v_raw_ingest_start_time}
##response_code,attribute_changed_value = process_log_updation(update_info_dict,v_zone)
##print("3: ",v_key_val, response_code,attribute_changed_value)
##
##
##v_key_val_pattern='{}-{}-'.format(v_data_source,v_ingestion_subject)
##v_process='raw2process' #process2rds  #raw2rds
##response_code,records = scan_process_log(v_key_val_pattern,v_process)
##print("4: ",v_key_val_pattern,response_code,records)

##v_key_val="jde-gross_trade_sales_report"
##response = scan_dynamo_config_by_key(v_key_val)
##print("response=",response)

