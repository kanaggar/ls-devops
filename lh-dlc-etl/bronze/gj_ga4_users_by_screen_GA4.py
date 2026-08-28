import sys
import paramiko
from awsglue.utils import getResolvedOptions
import re
import sys
import json
import logging
from datetime import datetime, timedelta
from io import BytesIO
from re import compile
import utility_modules
from typing import List, Tuple
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (Dimension, Metric, DateRange)
from google.analytics.data_v1beta.types import RunReportRequest, RunRealtimeReportRequest
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.oauth2 import service_account
from os import environ, getcwd, listdir, remove
from os.path import join
from csv import QUOTE_ALL
from shutil import rmtree
from pandas import DataFrame
from numpy import loadtxt
from boto3 import resource, client
import boto3
from botocore.exceptions import NoCredentialsError, PartialCredentialsError
from os import listdir, remove, environ
import ast
from ftplib import FTP
import pandas as pd
from tempfile import NamedTemporaryFile

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

""" This Program is built to extract dimensions and metrics from GA4 """

class GA4Exception(Exception):
    '''base class for GA4 exceptions'''

class GA4RealTimeReport:
    """class to query GA4 real time report"""

    def __init__(self, property_id, ga_creds):
        self.property_id = property_id
        # Create credentials from the dictionary
        credentials = service_account.Credentials.from_service_account_info(ga_creds)
        # Create the client
        self.client = BetaAnalyticsDataClient(credentials=credentials)
        # self.client = BetaAnalyticsDataClient()

    def query_report(self, dimensions: List[str], metrics: List[Metric], row_limit: int=200000, quota_usage: bool=False):
        """
        :param dimensions: categorical attributes (age, country, city, etc)
        :type dimensions: [dimension type]
                :param dimensions: categorical attributes (age, country, city, etc)

        :param metrics: numeric attributes (views, user count, active users)
        :type metrics: [metric type]

        """
        try:
            dimension_list = [Dimension(name=dim) for dim in dimensions]
            metrics_list = [Metric(name=m) for m in metrics]
            report_request = RunRealtimeReportRequest(
                property=f'properties/{self.property_id}',
                dimensions=dimension_list,
                metrics=metrics_list,
                limit=row_limit,
                return_property_quota=quota_usage,

            )
            response = self.client.run_realtime_report(report_request)
            output = {}
            if 'property_quota' in response:
                output['quota'] = response.property_quota

            # construct the dataset
            headers = [header.name for header in response.dimension_headers] + [header.name for header in response.metric_headers]
            rows = []
            for row in response.rows:
                rows.append(
                    [dimension_value.value for dimension_value in row.dimension_values] + \
                    [metric_value.value for metric_value in row.metric_values])
            output['headers'] = headers
            output['rows'] = rows
            return output
        except Exception as error:
            raise GA4Exception from error

class GA4Report:
    """ Class used to Return a customized report of your Google Analytics event data."""

    def __init__(self, property_id, ga_creds):
        self.property_id = property_id
        # Create credentials from the dictionary
        credentials = service_account.Credentials.from_service_account_info(ga_creds)
        # Create the client
        self.client = BetaAnalyticsDataClient(credentials=credentials)
        # self.client = BetaAnalyticsDataClient()

    def run_report(self, dimensions: List[str], metrics: List[Metric], date_ranges: List[DateRange], offset_row: int=0, row_limit: int=200000, keep_empty_rows: bool=True, quota_usage: bool=False):
        """
        :param start_date: The inclusive start date for the query in the format YYYY-MM-DD.
        :param end_date: The inclusive end date for the query in the format YYYY-MM-DD.
        """
        try:
            dimension_list = [Dimension(name=dim) for dim in dimensions]
            metrics_list = [Metric(name=m) for m in metrics]
            
            # date_range = DateRange(start_date=start_date, end_date=end_date)
            # date_ranges = [DateRange(start_date=date_range[0], end_date=date_range[1]) for date_range in date_ranges]

            report_request = RunReportRequest(
                property=f'properties/{self.property_id}',
                dimensions=dimension_list,
                metrics=metrics_list,
                limit=row_limit,
                return_property_quota=quota_usage,
                date_ranges=date_ranges,
                offset=offset_row,
                keep_empty_rows=keep_empty_rows
            )
            response = self.client.run_report(report_request)
            output = {}
            if 'property_quota' in response:

                output['quota'] = response.property_quota

            # construct the dataset
            headers = [header.name for header in response.dimension_headers] + [header.name for header in response.metric_headers]
            rows = []
            for row in response.rows:
                rows.append(
                    [dimension_value.value for dimension_value in row.dimension_values] + \
                    [metric_value.value for metric_value in row.metric_values])

            output['headers'] = headers
            output['rows'] = rows
            output['row_count'] = response.row_count
            output['metadata'] = response.metadata
            output['response'] = response
            return output
        except Exception as error:
            logger.error(f"Error in GA4Report: {error}")
            raise GA4Exception(f"Error running GA report: {str(error)}") from error

######################################################################################################

# Write DataFrame to CSV
def write_df_to_csv(df, local_path):
    try:
        df.to_csv(local_path, index=False)
        logger.info(f"Data written to CSV at {local_path}")
    except Exception as e:
        logger.error(f"Error writing DataFrame to CSV: {e}")
        raise

# FTP function to download the CSV from Citrix
def download_file_from_citrix(v_env, file_path, local_path, app_name):

    try:
        # Initialize FTP client using the utility function
        ftp_client = utility_modules.get_ftp_server_conn(v_env)
        logger.info("{app_name}: Initialized FTP client - {ftp_client}".format(app_name=app_name, ftp_client=ftp_client))
        df = pd.DataFrame()
        
        # Save the data to a temporary CSV file
        with NamedTemporaryFile() as tmp:
            write_df_to_csv(df, local_path)
            
            # Open a local file to write the downloaded data
            with open(local_path, 'wb') as f:
                ftp_client.retrbinary(f"RETR {file_path}", f.write)
            
            ftp_client.quit()
            logger.info(f"File downloaded from Citrix: {file_path} to local path: {local_path}")
        
    except Exception as e:
        logger.error(f"Error downloading file from Citrix: {e}")
        raise

# Function to read global_user_ids from the downloaded CSV file
def get_global_user_ids_from_csv(local_path: str) -> set:
    try:
        df = pd.DataFrame()
        # Load the CSV into a DataFrame
        df = pd.read_csv(local_path)
        # Assuming the global_user_ids are stored in a column named 'global_users_id'
        return set(df['global_users_id'].dropna())  # Return a set for fast lookup
    except Exception as e:
        logger.error(f"Error reading the CSV file: {e}")
        raise

# Function to filter GA4 report rows based on user_ids
def filter_ga_report_by_user_ids(df: pd.DataFrame, global_user_ids: set) -> pd.DataFrame:
    """Filter the DataFrame based on global_user_ids"""
    return df[df['customEvent:actor'].isin(global_user_ids)]  # Adjust the 'user_id' column if needed
    
def ga_to_s3(v_config_key):
    start_timestamp = datetime.today().strftime("%Y-%m-%d-%H:%M:%S")


    current_ts = datetime.now()
    v_year, v_month, v_day =current_ts.year, current_ts.month, current_ts.day
    current_ts_formatted2 = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    v_process_start_time = current_ts_formatted2
    current_ts_formatted = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    logger.info("current_ts_formatted=", current_ts_formatted)
    ######################################################################################################
    app_name = ''
    v_error = ''
    v_error_short = ''
    v_is_raw_ingested = 'No'
    v_raw_folder_name = ''
    v_file_size = 0
    v_layer_type = "RAW"
    v_end_zone = 'na'
    v_id_key = 'NA'
    insert_flag = False
    notification_update_items = {'id_key': 'NA', 'glue_ingest_job_id': 'NA', 'glue_ingest_job_run_id': 'NA',
                                 'app_name': 'NA', 'wf_name': 'NA', 'src_file_name': 'NA'}

    try:
        args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
        v_env = args['ENV'].lower().strip()
        logger.info("v_env={}".format(v_env))

        v_config_key = args['config_key']
        notification_update_items['id_key'] = v_config_key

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
        notification_update_items['app_name'] = app_name

        job_id = args['JOB_NAME']
        notification_update_items['glue_ingest_job_id'] = job_id
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
        v_job_run_id = utility_modules.get_glue_job_run_id(job_id)
        notification_update_items['glue_ingest_job_run_id'] = v_job_run_id
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=v_job_run_id))

        v_secret_name = config_record["secret_name"].format(ENV=ENV)
        print("v_secret_name=",v_secret_name)
        property_id = config_record["property_id"]
        print("property_id=",property_id)
        v_ingestion_subject = config_record["ingestion_subject"]
        print("v_ingestion_subject=",v_ingestion_subject)
        v_raw_s3_bucket_name = config_record["raw_s3_bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        print("v_raw_s3_bucket_name=",v_raw_s3_bucket_name)
        v_raw_s3_path = config_record["raw_s3_path"]
        print("v_raw_s3_path=",v_raw_s3_path)
        v_file_pattern = config_record["file_pattern"]
        print("v_file_pattern=",v_file_pattern)
        v_zone = config_record["processing_zone"]
        print("v_zone=",v_zone)
        v_data_source = config_record["source"]
        ga_file_name = config_record["filename"]
        ga_file_pattern = config_record["file_pattern"]
        file_path = config_record["citrix_file_path"]
        current_ts_formatted = str(datetime.utcnow().strftime('%Y%m%d%H%M%S%f'))
        v_id_key = "{}-{}-{}".format(v_data_source, v_ingestion_subject, current_ts_formatted)
        logger.info("{app_name}: ID-Key for log record generation:{v_id_key}".format(app_name=app_name, v_id_key=v_id_key))
                
        # Set Google Application Credentials
        creds = utility_modules.get_ga_server_conn(v_secret_name)
        ga_creds = json.loads(creds['ga_creds'])
        # environ['GOOGLE_APPLICATION_CREDENTIALS'] = creds['ga_creds']
        logger.info(f"Type of ga_creds: {type(ga_creds)}")
        logger.info(f"ga_creds content: {ga_creds}")
        
        notification_update_items['wf_name'] = config_record["wf_name"].format(ENV=ENV)

        v_starting_zone = v_zone
        if v_starting_zone.lower() == 'raw_start':
            v_end_zone = 'raw_end'
        else:
            v_end_zone = v_zone

        v_target_s3_path = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
        logger.info("{app_name}: Partition value:{v_target_s3_path}".format(app_name=app_name,v_target_s3_path=v_target_s3_path))

        v_final_s3_path = "{}{}".format(v_raw_s3_path, v_target_s3_path)
        logger.info("{app_name}: Final S3 output path:{v_final_s3_path}".format(app_name=app_name,v_final_s3_path=v_final_s3_path))

        v_raw_folder_name = "s3://{}/{}".format(v_raw_s3_bucket_name, v_final_s3_path)
        logger.info("{app_name}: Raw S3 output folder name:{v_raw_folder_name}".format(app_name=app_name,v_raw_folder_name=v_raw_folder_name))

        logger.info("{app_name}: File pattern:{v_file_pattern}".format(app_name=app_name, v_file_pattern=v_file_pattern))

        s3_path_list = [v_raw_s3_bucket_name + "~" + v_raw_s3_path]
        s3_valid_flg = utility_modules.s3_path_dtls_valid_n_create(s3_path_list)
        logger.info(
            "{app_name}: bucket existence status:{s3_valid_flg}".format(app_name=app_name, s3_valid_flg=s3_valid_flg))

        if not s3_valid_flg:
            error_msg = "S3 bucket name and path not exist,{}-{}".format(v_raw_s3_bucket_name, v_raw_s3_path)
            logger.error("{app_name}: error:{error_msg}".format(app_name=app_name, error_msg=error_msg))
            raise ValueError(error_msg)

        ################Prepare log information for insert into lfs-lh-dlc-execution-log dynamodb table#######################
        log_dynamodb_items = {'id_key': v_id_key, 'raw_ingest_start_time': start_timestamp,
                              'data_source': v_data_source,
                              'glue_ingest_job_id': job_id, 'glue_ingest_job_run_id': v_job_run_id,
                              'ingestion_subject': v_ingestion_subject, 'raw_file_name': f"{ga_file_name}{ga_file_pattern}",
                              'bucket_name': v_raw_s3_bucket_name, 'target_s3_path': v_final_s3_path,
                              #'src_create_date': v_modified_file_timestamp, 
                              'src_file_name': ga_file_name,
                              #'src_file_path': ftp_folder_location, 'file_size': v_file_size
                              }
        logger.info("{app_name}: Items prepared to insert into log table:{log_dynamodb_items}".format(app_name=app_name,log_dynamodb_items=log_dynamodb_items))
        
        # Download the global_user_ids CSV file from Citrix
        local_path = '/tmp/{}{}'.format(ga_file_name, ga_file_pattern)
        download_file_from_citrix(v_env, file_path, local_path, app_name)
        
        # Read the global user ids from the CSV file
        global_user_ids = get_global_user_ids_from_csv(local_path)

       # ingestion logic starts
       # Use GA4Report to generate a report
        
        ga_report = GA4Report(property_id, ga_creds)
        print("ga_report=",ga_report)
        dimensions = config_record["dimension_name"]  # Getting from DynamoDB
        print("dimensions=",dimensions)
        print("dimensions=",type(dimensions))
        metrics = config_record["metric_name"]  # Getting from DynamoDB
        print("metrics=",metrics)
        print("metrics=",type(metrics))
        stream_ids = config_record["stream_id"]  # Getting from DynamoDB

        # Manually set the date range
        start_date = (datetime.now().replace(day=1) - timedelta(days=1)).replace(day=1).strftime("%Y-%m-%d")  # First day of the previous month
        end_date = (datetime.now().replace(day=1) - timedelta(days=1)).strftime("%Y-%m-%d")  # Last day of the previous month
        print("Start date:", start_date)
        print("End date:", end_date)
        
        date_ranges = [DateRange(start_date=start_date, end_date=end_date)]
        print("date_ranges=",date_ranges)
        print("date_ranges=",type(date_ranges))
        
        logger.info(f"Running report with dimensions: {dimensions}, metrics: {metrics}, date_ranges: {date_ranges}")
        try:
            report_output = ga_report.run_report(dimensions, metrics, date_ranges=date_ranges)
        except Exception as e:
            logger.error(f"Error running GA report: {str(e)}")
            raise
        df = DataFrame(report_output['rows'], columns=report_output['headers'])
        # Filter the dataframe based on multiple values
        df = df[df['streamId'].isin(stream_ids)]
        
        # Filter the GA4 report based on global user IDs
        df_filtered = filter_ga_report_by_user_ids(df, global_user_ids)
        
        
        #logger.info(f"GA4 Report Data: {df}")
        s3 = boto3.client('s3')
        csv_buffer = BytesIO()
        df.to_csv(csv_buffer, index=False)
        csv_buffer.seek(0)
        
        # Initialize variables for logging
        v_is_raw_ingested = 'No'  # Default value
        v_raw_ingest_errors = ''
        
        # Try to upload to S3
        try:
            key = f"{v_final_s3_path}{ga_file_name}{ga_file_pattern}"
            logger.info(f"Uploading to S3 with key: {key}")
            s3.put_object(Bucket=v_raw_s3_bucket_name, Key=key, Body=csv_buffer.getvalue())
            logger.info(f"Uploaded GA4 report to S3: {v_final_s3_path}")
            v_is_raw_ingested = 'Yes'  # Set to 'Yes' if upload is successful
        except Exception as e:
            v_raw_ingest_errors = str(e)
            v_is_raw_ingested = 'No'  # Set to 'No' if upload failed
            logger.error(f"Failed to upload GA4 report to S3: {v_raw_ingest_errors}")
        
        # Prepare items for DynamoDB logging
        exec_log_dynamodb_items = utility_modules.prepare_log_info_items(log_dynamodb_items, v_raw_ingest_errors, v_is_raw_ingested)
        
        logger.info(f"{app_name}: Items prepared to insert into log table: {exec_log_dynamodb_items}")
        
        # Insert log into DynamoDB
        if v_is_raw_ingested == 'Yes':
            log_error_code = utility_modules.process_log_insertion(exec_log_dynamodb_items)
            if log_error_code == 'ValidationException':
                logger.error(f"{app_name}: Items insertion into log table failed")
                raise ValueError("Items insertion into log table failed")
            else:
                insert_flag = True
                logger.info(f"{app_name}: Items inserted into log table")
        else:
            logger.error(f"{app_name}: S3 ingestion failed, no log inserted.")
            
       # Updating is_raw_ingested = 'No' for already non-processed records
        v_process = config_record["raw_pickup_location"]
        v_key_val_pattern = "{}-{}-".format(v_data_source, v_ingestion_subject)
        logger.info("{app_name}: v_key_val_pattern=[{v_key_val_pattern}]".format(app_name=app_name,
                                                                                 v_key_val_pattern=v_key_val_pattern))
        response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)

        if len(records) > 1:
            latest_record = max(records, key=lambda x: x['raw_ingest_start_time'])

            for record in records:
                v_key_val = record["ID-Key"]
                v_raw_ingest_start_time = record["raw_ingest_start_time"]
                v_is_raw_ingested = 'No'
                # keeping one record always empty
                if latest_record["raw_ingest_start_time"] != v_raw_ingest_start_time:
                    update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                                        'is_raw_ingested': v_is_raw_ingested}
                    logger.info("{app_name}: process log update dict:{update_info_dict}".format(app_name=app_name,
                                                                                                update_info_dict=update_info_dict))
                    response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict,
                                                                                                  v_starting_zone)
                    logger.info(
                        "{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(
                            app_name=app_name, response_code=response_code,
                            attribute_changed_value=attribute_changed_value))


    except Exception as e:
        v_error = str(e)
        v_file_size = 0
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name, v_error=v_error))

    ############################################### POST-PROCESS LOGGING ACTIVITY STARTS #######################################################
    if len(v_error) > 500:
        try:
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

    try:
        if insert_flag:
            update_info_dict = {'ID-Key': v_id_key, 'raw_ingest_start_time': start_timestamp,
                                'raw_file_name': f"{ga_file_name}{ga_file_pattern}", 'raw_folder_name': v_raw_folder_name,
                                'is_raw_ingested': v_is_raw_ingested, 'raw_ingest_errors': v_error_short}
            logger.info("{app_name}: process log update dict:{update_info_dict}".format(app_name=app_name,
                                                                                        update_info_dict=update_info_dict))
            response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
            logger.info(
                "{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(
                    app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))
    except Exception as e:
        v_error = v_error_short + " Error from process log update " + str(e)

    if v_error != "":
        utility_modules.message_content(notification_update_items, v_error, v_layer_type, v_env)
        raise RuntimeError(
            "{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,
                                                                                                   v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,
                                                                                        v_config_key=v_config_key))
    ############################################### PROCESS LOGGING ACTIVITY ENDS #######################################################