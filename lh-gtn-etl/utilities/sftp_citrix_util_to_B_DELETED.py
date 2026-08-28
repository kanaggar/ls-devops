import sys
import ftplib
import ssl
from io import BytesIO
import io
import boto3
import datetime
from datetime import datetime
import yaml
from dateutil import parser
import time
import pytz
from pytz import timezone
import os
import sftp_citrix_common
from dataclasses import dataclass
from botocore.exceptions import ClientError
import json
from io import StringIO
from boto3.dynamodb.conditions import Key, Attr
from botocore.exceptions import ClientError

@dataclass
class SftpCitrixMetadata:
    subject_area: str
    file_name: str
    file_type: str
    bucket_name: str
    sftp_folder_path: str
    last_process_date: str
    bucket_path: str
    
control_dyn = boto3.resource('dynamodb')
s3 = boto3.resource('s3')
client = boto3.client('s3')
secretsmanagerclient = boto3.client('secretsmanager')
secret_name = "sftp_citrix_conn_dtls"
logdatetime = str(datetime.today().strftime("%Y-%m-%d-%H:%M:%S"))
loaddatetime = str(datetime.now())

success_arn_topic = "arn:aws:sns:us-east-1:711121657991:sp-gtn-sns-topic-success"
failure_arn_topic = "arn:aws:sns:us-east-1:711121657991:sp-gtn-sns-topic-failure"
sns_client = boto3.client('sns')

def get_table_items(table_name, sub_area, file_name):
    control_table = control_dyn.Table(table_name)
    resp = control_table.query(
        KeyConditionExpression='subject_area = :sub_area and file_name = :file_name',
        ExpressionAttributeValues={
            ':sub_area': sub_area,
            ':file_name': file_name
            },
            )
    metadata = get_items_class(resp['Items'])
    return metadata
    
def get_items_class(response):
    metadata = ''
    subject_area = ''
    file_name = ''
    file_type = ''
    bucket_name = ''
    sftp_folder_path = ''
    last_process_date = ''
    bucket_path = ''
    for get_item in response:
        subject_area = str(get_item['subject_area'])
        file_name = str(get_item['file_name'])
        file_type = str(get_item['file_type'])
        sftp_folder_path = str(get_item['sftp_folder_path'])
        bucket_name = str(get_item['target_bucket_name'])
        last_process_date = str(get_item['sftp_file_timestamp'])
        bucket_path = str(get_item['target_bucket_path'])
    metadata_items = SftpCitrixMetadata(subject_area, file_name, file_type, bucket_name, sftp_folder_path, last_process_date, bucket_path)
    return metadata_items
    
def get_table_update_item(table_name, sub_area, file_name, update_value):
    control_table = control_dyn.Table(table_name)
    resp = control_table.update_item(
        Key={
            'subject_area': sub_area,
            'file_name': file_name
            },
            UpdateExpression='SET sftp_file_timestamp = :update_value, last_run_time = :logdatetime',
            ExpressionAttributeValues={
                ':update_value': update_value,
                ':logdatetime': logdatetime
                }
                )
    return "Y"
    
def get_sftp_file_timestamp(ftp_client, sftp_file_name):
    remote_file_timestamp = ftp_client.sendcmd("MDTM " + sftp_file_name)[4:].strip()
    mod_time = str(parser.parse(remote_file_timestamp))
    utc_timestamp = datetime.strptime(mod_time,'%Y-%m-%d %H:%M:%S').astimezone(pytz.timezone('US/Eastern')).strftime("%Y-%m-%d %H:%M:%S")
    return utc_timestamp

def s3_write(ftp_client, sftp_file_name, bucket_name, bucket_path, file_name):
    flg = False
    try:
        ftp_file = io.BytesIO()
        ftp_client.retrbinary("RETR " + sftp_file_name, ftp_file.write)
        ftp_file.seek(0)
        s3.Object(bucket_name, bucket_path+ file_name).put(Body=ftp_file)
        flg = True
    except botocore.exceptions.ClientError as e:
        if e.response['Error']['Message'] == 'NoSuchKey':
            print('No Such Object')
        else:
            print(e.response)
    return flg

def get_sftp_client_conn():
    sftp_conn_dtls = get_sftp_conn_dtls()
    ftp_client = sftp_citrix_common.ImplicitFTP_TLS()
    ftp_client.connect(host=sftp_conn_dtls.get('sftp_citrix_host'), port=int(sftp_conn_dtls.get('sftp_citrix_port')))
    ftp_client.login(user=sftp_conn_dtls.get('sftp_citrix_username'), passwd=sftp_conn_dtls.get('sftp_citrix_password'))
    ftp_client.prot_p()
    return ftp_client
    
def get_sftp_conn_dtls():
    secret_json = ''
    try:
        get_secret_value_response = secretsmanagerclient.get_secret_value(
            SecretId=secret_name
            )
        secret_string = get_secret_value_response['SecretString']
        secret_json = json.loads(secret_string)
    except ClientError as e:
        raise e
    return secret_json
    
def sftp_files_dtls(ftp_client, file_path, file_folder, file_name):
    ftp_client.cwd(file_path)
    sftp_flie_path = ftp_client.nlst()
    year = str(datetime.now().year)
    sftp_folder_name=''
    sftp_file_path = {}
    inc = 0
    for folder_name in sftp_flie_path:
        if file_folder in folder_name:
            ftp_client.cwd(file_path+folder_name+"/")
            sub_flie_path = ftp_client.nlst()
            for sub_fld in sub_flie_path:
                ftp_client.cwd(file_path+folder_name+"/"+sub_fld+"/")
                sub_mnth_fld_path = ftp_client.nlst()
                if len(sub_mnth_fld_path) > 1:
                    upper_list = [fld_name.upper() for fld_name in sub_mnth_fld_path]
                    result = any(file_name.upper() in name for name in upper_list)
                    if result:
                        for sub_mnth_fld in sub_mnth_fld_path:
                            if file_name.upper() in sub_mnth_fld.upper() and ".zip" not in sub_mnth_fld:
                                sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"
                                inc += 1
                                sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sub_mnth_fld
                    else:
                        for sub_mnth_fld in sub_mnth_fld_path:
                            if "." not in sub_mnth_fld:
                                print(sub_mnth_fld + "is a directory")
                                sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"+sub_mnth_fld+"/"
                                ftp_client.cwd(sftp_full_path)
                                sftp_file_lst = ftp_client.nlst()
                                sftp_last_file = sftp_file_lst[0]
                                if file_name.upper() in sftp_last_file.upper() and ".zip" not in sub_mnth_fld:
                                    inc += 1
                                    sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sftp_last_file
                        
                elif ".zip" in sub_mnth_fld_path[0]:
                    sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"
                    inc += 1
                    sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sub_mnth_fld_path[0]
                elif len(sub_mnth_fld_path) == 1:
                    target_path = sub_mnth_fld_path[0]
                    sftp_full_path = file_path+folder_name+"/"+sub_fld+"/"+target_path+"/"
                    ftp_client.cwd(sftp_full_path)
                    sftp_file_lst = ftp_client.nlst()
                    sftp_last_file = sftp_file_lst[0]
                    inc += 1
                    sftp_file_path[sub_fld+"_"+str(inc)] = sftp_full_path+","+sftp_last_file
    return sftp_file_path
    
def save_csv(df_csv, bkt_name, file_path):
    try:
        csv_buffer = StringIO()
        df_csv.to_csv(csv_buffer)
        s3.Object(bkt_name, file_path).put(Body=csv_buffer.getvalue())
    except botocore.exceptions.ClientError as e:
        if e.response['Error']['Message'] == 'NoSuchKey':
            print('No Such Object')
        else:
            print(e.response)
    return "SUCCESS"
    
def insert_log_items_dynamo(table_name, item_dict):
    audit_table = control_dyn.Table(table_name)
    try:
        response = audit_table.put_item(
            Item={
                "ID-Key": item_dict.get('ID-Key'),
                "raw_ingest_start_time": item_dict.get('raw_ingest_start_time'),
                "data_source": item_dict.get('data_source'),
                "glue_ingest_job_id": item_dict.get('glue_ingest_job_id'),
                "glue_ingest_job_run_id": item_dict.get('glue_ingest_job_run_id'),
                "glue_process_job_id": item_dict.get('glue_process_job_id'),
                "glue_process_job_run_id": item_dict.get('glue_process_job_run_id'),
                "glue_rds_job_id": item_dict.get('glue_rds_job_id'),
                "glue_rds_job_run_id": item_dict.get('glue_rds_job_run_id'),
                "ingestion_subject": item_dict.get('ingestion_subject'),
                "is_process_ingest": item_dict.get('is_process_ingest'),
                "is_raw_ingested": item_dict.get('is_raw_ingested'),
                "is_rds_ingested": item_dict.get('is_rds_ingested'),
                "process_end_time": item_dict.get('process_end_time'),
                "process_error": item_dict.get('process_error'),
                "process_file_name": item_dict.get('process_file_name'),
                "process_folder_name": item_dict.get('process_folder_name'),
                "process_start_time": item_dict.get('process_start_time'),
                "process_zone_qualitycheck": item_dict.get('process_zone_qualitycheck'),
                "raw_file_name": item_dict.get('raw_file_name'),
                "raw_folder_Name": item_dict.get('raw_folder_Name'),
                "raw_ingest_end_time": item_dict.get('raw_ingest_end_time'),
                "raw_ingest_errors": item_dict.get('raw_ingest_errors'),
                "rds_end_time": item_dict.get('rds_end_time'),
                "rds_error": item_dict.get('rds_error'),
                "rds_start_time": item_dict.get('rds_start_time'),
                "src_create_date": item_dict.get('src_create_date'),
                "src_file_name": item_dict.get('src_file_name'),
                "src_file_path": item_dict.get('src_file_path'),
                "src_Filesize": item_dict.get('src_Filesize')
                }
                )
        response_code=response['ResponseMetadata']['HTTPStatusCode']
    except Exception as e:
        print("process_log_insertion: ERROR Captured during actual data insertion:{}".format(e))
        raise e
    if response_code != 200:
        raise RuntimeError("process_log_insertion: ERROR in data scan, as response_code is not Equal to 200 ")
        
    return response_code
    
def get_cetrix_items(table_name, key_prefix):
    try:
        control_table = control_dyn.Table(table_name)
        resp = control_table.scan(
            FilterExpression=Attr('ID-Key').begins_with(key_prefix)
            )
    except Exception as e:
        print("scan_process_log: ERROR Captured during actual data scan:{}".format(e))
        raise e 
        
    response_code=resp['ResponseMetadata']['HTTPStatusCode']
    print("response_code:",response_code)
    if response_code != 200:
        raise RuntimeError("scan_process_log: ERROR in data scan, as response_code is not Equal to 200 ")
    metadata = resp['Items']
    return metadata
    
def get_sftp_file_last_dt(table_name, file_name, file_path):
    control_table = control_dyn.Table(table_name)
    try:
        resp = control_table.scan(
            FilterExpression=Attr('src_file_name').eq(file_name) & Attr('src_file_path').eq(file_path)
            )
    except Exception as e:
        print("scan_process_log: ERROR Captured during actual data scan:{}".format(e))
        raise e 
        
    response_code=resp['ResponseMetadata']['HTTPStatusCode']
    print("response_code:",response_code)
    if response_code != 200:
        raise RuntimeError("scan_process_log: ERROR in data scan, as response_code is not Equal to 200 ")
    sftp_file_upload_dt = resp['Items']
    return sftp_file_upload_dt
    
def get_raw_file_list(table_name):
    control_table = control_dyn.Table(table_name)
    resp = control_table.scan(
        FilterExpression=Attr('raw_ingest_date_time').begins_with('2023-07-26')
        )
    raw_list = resp['Items']
    return raw_list
    
def get_process_ingest_file_list(table_name):
    control_table = control_dyn.Table(table_name)
    try:
        resp = control_table.scan(
            FilterExpression=Attr('data_source').eq('Citrix') & (Attr('is_process_ingest').eq('No') | Attr('is_process_ingest').eq(''))
            )
    except Exception as e:
        print("scan_process_log: ERROR Captured during actual data scan:{}".format(e))
        raise e 
        
    response_code=resp['ResponseMetadata']['HTTPStatusCode']
    print("response_code:",response_code)
    if response_code != 200:
        raise RuntimeError("scan_process_log: ERROR in data scan, as response_code is not Equal to 200 ")
    process_list = resp['Items']
    return process_list
    
def save_as_csv(df_xl_op, csv_bucket_name, csv_name):
    try:
        csv_buffer = StringIO()
        df_xl_op.to_csv(csv_buffer)
        s3.Object(csv_bucket_name, csv_name).put(Body=csv_buffer.getvalue())
    except botocore.exceptions.ClientError as e:
        if e.response['Error']['Message'] == 'NoSuchKey':
            print('No Such Object')
        else:
            print(e.response)
    return "SUCCESS"
    
def update_process_log_items(table_name, id_key, raw_ingest_start_time, process_item_dict):
    control_table = control_dyn.Table(table_name)
    try:
        glue_process_job_id,glue_process_job_run_id,is_process_ingest,process_end_time,process_error,process_file_name,process_folder_name,process_start_time,process_zone_qualitycheck = process_item_dict.get('glue_process_job_id'),process_item_dict.get('glue_process_job_run_id'),process_item_dict.get('is_process_ingest'),process_item_dict.get('process_end_time'),process_item_dict.get('process_error'),process_item_dict.get('process_file_name'),process_item_dict.get('process_folder_name'),process_item_dict.get('process_start_time'),process_item_dict.get('process_zone_qualitycheck')
    
        resp = control_table.update_item(
            Key={
                'ID-Key': id_key,
                'raw_ingest_start_time': raw_ingest_start_time
                },
                UpdateExpression='SET glue_process_job_id = :glue_process_job_id, glue_process_job_run_id = :glue_process_job_run_id, is_process_ingest = :is_process_ingest, process_end_time = :process_end_time, process_error = :process_error, process_file_name = :process_file_name,process_folder_name = :process_folder_name, process_start_time = :process_start_time, process_zone_qualitycheck = :process_zone_qualitycheck',
                ExpressionAttributeValues={
                    ':glue_process_job_id': glue_process_job_id,
                    ':glue_process_job_run_id': glue_process_job_run_id,
                    ':is_process_ingest': is_process_ingest,
                    ':process_end_time': process_end_time,
                    ':process_error': process_error,
                    ':process_file_name': process_file_name,
                    ':process_folder_name': process_folder_name,
                    ':process_start_time': process_start_time,
                    ':process_zone_qualitycheck': process_zone_qualitycheck
                    }
                    )
    except Exception as e:
        print("process_log_updation: ERROR Captured during actual data Update:{}".format(e))
        raise e 
    return "Y"
    
def message_content(msg_map, msg_type, topic_arn):
    msg_map['Message'] = msg_type
    Subject = ""
    email_notification = "Failure"
    try:
        if msg_type == "SUCCESS":
            Subject = "files Successfully Loaded"
        else:
            Subject = " files not ingested in process layer"
        publishEmailNotification(json.dumps(msg_map), Subject, topic_arn)
        email_notification = "Success"
    except Exception as e:
        print(e)
        print('Error getting for mail notification process')
        raise e
    return email_notification


def publishEmailNotification(msg, sub, targetArn):
    response = sns_client.publish(
        TargetArn=targetArn,
        Message=msg,
        Subject=sub
    )
    return response

def schema_validation_flg(pay_to_jde_schema_list,pay_to_ora_schema_list,jde_schema_list,ora_schema_list,xl_col_list):
    if pay_to_jde_schema_list == xl_col_list:
        return "Y"
    elif pay_to_ora_schema_list == xl_col_list:
        return "Y"
    elif jde_schema_list == xl_col_list:
        return "Y"
    elif ora_schema_list == xl_col_list:
        return "Y"
    else:
        return "N"