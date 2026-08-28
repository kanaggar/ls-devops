import sys
import logging
from datetime import datetime
from datetime import date, timedelta
from awsglue.utils import getResolvedOptions
import utility_modules
from json import dumps
from requests import request
from base64 import b64decode
from pandas import read_csv
from io import StringIO
from boto3 import client
import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
client_s3 = boto3.client('s3')
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME'])

######################################################################################################
def start_end_date():
    '''
    Logic: Generating Start and End Date based on Previous 10 days excluding Present Day
    '''
    startdate = str(date.today()-timedelta(17))
    # The API accepts one month difference in start date and end date and the number of days should be 30
    #startdate = '2022-05-24'
    #enddate = '2022-06-01'
    enddate = str(date.today()+timedelta(1))
    #enddate = str(date.today())
    return startdate, enddate

def base64_to_csv(report_output):
    # Converting Base64 Format into CSV Format
    base64_bytes = report_output['file'].encode('ascii')
    message_bytes = b64decode(base64_bytes)
    message = message_bytes.decode('ascii')
    return message

def storing_to_s3( message, report, startdate, enddate, v_raw_s3_bucket_name, v_raw_s3_path):
    dataframe = read_csv(StringIO(message), low_memory=False)
    dataframe.to_csv(f"{report}_{startdate}_{enddate}.csv",index=False)
    client_s3.upload_file(f"{report}_{startdate}_{enddate}.csv",\
                               v_raw_s3_bucket_name, v_raw_s3_path + \
                                   f"/Voice_{report}_{startdate}_{enddate}.csv")
    print(f"{report}_{startdate}_{enddate}.csv",\
                               v_raw_s3_bucket_name, v_raw_s3_path + \
                                   f"/Voice_{report}_{startdate}_{enddate}.csv")
    print(f"\nVoice_{report}_{startdate}_{enddate}.csv uploaded on S3 Successfully")
    logger.info(
            f"\n{report}_{startdate}_{enddate}.csv uploaded on S3 Successfully".format(report=report, startdate=startdate, enddate=enddate))

    
def api_to_s3(v_config_key):
    global v_raw_s3_path
    v_env = args['ENV']
    output_data_count = 0
    v_key_val, v_raw_ingest_start_time, v_zone, app_name = "NA", "NA", "NA", "NA"
    v_error = ""
    v_raw_folder_name = ""
    v_layer_type = "DB_RAW"
    raw_update_items = {'id_key': v_config_key, 'glue_ingest_job_id': 'NA', 'glue_ingest_job_run_id': 'NA',
                        'app_name': 'NA',
                        'glue_wf_name': 'NA', 'raw_ingestion_output_path': 'NA', 'incremental_fetch_expr': 'NA',
                        'current_query_being_run': 'NA'}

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
        v_ingestion_subject = config_record["ingestion_subject"]
        v_zone = config_record["processing_zone"]
        v_raw_s3_bucket_name = config_record["src_s3_bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                                          AWS_REGION_NAME=AWS_REGION_NAME)
        v_dest_s3_bucket_name = config_record["dest_s3_bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                                          AWS_REGION_NAME=AWS_REGION_NAME)
        v_raw_s3_path = config_record["raw_s3_path"]
        v_src_s3_path = config_record["src_s3_path"]
        v_token_url=config_record["token_url"]
        v_report_url=config_record["report_url"]
        v_report_to_fetch=config_record["report_to_fetch"]
        v_reports = list(v_report_to_fetch.split(','))
        v_api_secret_name=config_record["secret_name"].format(ENV=ENV)
        v_file_pattern = config_record["file_pattern"]

        try:
            v_glue_wf_name = config_record['glue_wf_name'].format(ENV=ENV)
        except Exception:
            v_glue_wf_name = "NA"

        raw_update_items['app_name'] = app_name
        raw_update_items['glue_wf_name'] = v_glue_wf_name

        logger.info("{app_name}: Master Job starting..for config-Key: {v_config_key} ".format(app_name=app_name,
                                                                                              v_config_key=v_config_key))

      ############################################### PRE-PROCESS LOGGING ACTIVITY STARTS #################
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
            "{app_name}: v_year,v_month,v_day are [{v_year},{v_month},{v_day}]".format(app_name=app_name, v_year=v_year,
                                                                                       v_month=v_month, v_day=v_day))

        ######################################################################################################
        #v_citrix_source_location = config_record["citrix_source_location"]
        v_key_val = "{}-{}-{}".format(v_data_source, v_ingestion_subject, current_ts_formatted2)
        logger.info("{app_name}: v_key_val=[{v_key_val}]".format(app_name=app_name, v_key_val=v_key_val))

        params_dict = {'data_source': v_data_source, 'ingestion_subject': v_ingestion_subject, 'job_id': job_id,
                       'job_run_id': job_run_id}

        metadata_initial_insert_dict_formed, v_key_val, v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(
            params_dict)
        logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(
            app_name=app_name, metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))

        response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
        logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,
                                                                                               response_code=response_code))

        v_target_s3_path = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
        logger.info("{app_name}: Partition value:{v_target_s3_path}".format(app_name=app_name,
                                                                            v_target_s3_path=v_target_s3_path))

        v_final_s3_path = "{}/{}".format(v_src_s3_path, v_target_s3_path)
        logger.info("{app_name}: Final S3 output path:{v_final_s3_path}".format(app_name=app_name,
                                                                                v_final_s3_path=v_final_s3_path))

        v_raw_folder_name = "s3://{}/{}".format(v_dest_s3_bucket_name, v_final_s3_path)
        logger.info("{app_name}: Raw S3 output folder name:{v_raw_folder_name}".format(app_name=app_name,
                                                                                       v_raw_folder_name=v_raw_folder_name))

        logger.info(
            "{app_name}: File pattern:{v_file_pattern}".format(app_name=app_name, v_file_pattern=v_file_pattern))


        access_key_id,access_key_secret = utility_modules.get_s3_conn(v_env,v_api_secret_name)
        logger.info("{app_name}: API server connection:{access_key_id}".format(app_name=app_name, access_key_id=access_key_id))

        startdate, enddate = start_end_date()
        for report in v_reports:
            token_payload = dumps({"accessKeyId": access_key_id, \
                                   "accessKeySecret": access_key_secret})
            token_headers = {'Content-Type': 'application/json'}
            token_response = request("POST", v_token_url, headers=token_headers, \
                                     data=token_payload)    
            if token_response.status_code !=200:
                print("\nToken URL has Response Error: ", token_response.status_code)
            else:
                print("\nToken URL Response Status: OK")    
                token_output = token_response.json()
                print("\nToken Generated...")   
                final_report_url = v_report_url + \
                    f"{report}?startDate={startdate}&endDate={enddate}&includeHeaders=true"
                report_payload = ""
                report_headers = {'Authorization': 'Bearer ' + token_output['access_token']}
                report_response = request("POST", final_report_url, \
                                          headers=report_headers, data=report_payload)  
                if report_response.status_code != 200:
                    print(f"\n{report}_{startdate}_{enddate} has Response Error: ", \
                          report_response.status_code)  
                else:
                    print(f"\n{report}_{startdate}_{enddate} has Response Status: OK")
                    report_output = report_response.json()  
                    # Converting Base64 Format into CSV Format
                    message = base64_to_csv(report_output)  
                    # Storing in Local & S3 Location
                    storing_to_s3(message, report, startdate, enddate, v_raw_s3_bucket_name, v_raw_s3_path)


        v_output_file_name = v_final_s3_path + f"Voice_{report}_{startdate}_{enddate}.csv"
        print("v_output_file_name",v_output_file_name)
        v_output_path = "s3://{}/{}".format(v_dest_s3_bucket_name, v_output_file_name)
        print("v_output_path",v_output_path)
        v_source_file_path =v_raw_s3_path+ f"/Voice_{report}_{startdate}_{enddate}.csv"
        print("v_source_file_path",v_source_file_path)

        logger.info("{app_name}: Started Copying the file from Source S3 Bucket".format(app_name=app_name))
        utility_modules.copy_s3_file(v_raw_s3_bucket_name,v_source_file_path,v_dest_s3_bucket_name,v_output_file_name)
        logger.info("{app_name}:File copied from Source S3 location to Bronze layer S3 location".format(app_name=app_name))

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

    update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                        'raw_folder_name': v_raw_folder_name, 'raw_file_name': f"Voice_{report}_{startdate}_{enddate}.csv",
                        'raw_ingest_errors': v_error_short}
    response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_zone)
    logger.info(
        "{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(
            app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))

    if v_error != "":
        #utility_modules.message_content(raw_update_items, v_error, v_layer_type, v_env)
        raise RuntimeError(
            "{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,
                                                                                                   v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,
                                                                                        v_config_key=v_config_key))