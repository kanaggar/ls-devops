import boto3
from io import BytesIO
from configparser import ConfigParser
from awsglue.utils import getResolvedOptions
import sys
import pandas as pd
import datetime
import logging
from psycopg2 import connect
from openpyxl import load_workbook
import psycopg2
import utility_modules
import openpyxl
from openpyxl import load_workbook
from openpyxl.utils.dataframe import dataframe_to_rows
from io import BytesIO
from tempfile import NamedTemporaryFile

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key', 'SSM_PARAMETER_NAME'])
v_config_key = args['config_key']
# Set up AWS S3 client
s3 = boto3.client('s3')
v_error = ""
redshift_update_items = {'id_key': v_config_key, 'glue_redshift_job_id': v_config_key, 'glue_redshift_job_run_id': 'NA','app_name': 'NA',
                        'glue_wf_name': 'NA', 'procedure_to_call': 'NA', 'target_table_name': 'NA'}


def get_running_job_id(job_name):
    session = boto3.session.Session()
    glue_client = session.client('glue')
    try:
        response = glue_client.get_job_runs(JobName=job_name)
        for res in response['JobRuns']:
            print("Job Run id is:"+res.get("Id"))
            print("status is:"+res.get("JobRunState"))
            if res.get("JobRunState") == "RUNNING":
                return res.get("Id")
        else:
            return None
    except ClientError as e:
        raise Exception("boto3 client error in get_status_of_job_all_runs: {}".format(e))
    except Exception as e:
        raise Exception("Unexpected error in get_status_of_job_all_runs: {}".format(e))

try:
    v_env = args['ENV'].lower().strip()

    AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)

    ######################################################################################################
    current_ts = datetime.datetime.now()
    today = datetime.date.today()
    previous_month = today - datetime.timedelta(days=today.day)
    previous_month_name = previous_month.strftime("%B")
    previous_year = previous_month.strftime("%Y")
    v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day
    current_ts_formatted2 = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))

    response = utility_modules.scan_dynamo_config_by_key(v_config_key)
    response_code = response['ResponseMetadata']['HTTPStatusCode']
    if response_code != 200:
        v_error = 'scan_dynamo_config_by_key fetch has failed for v_config_key={}'.format(v_config_key)

    config_records = response['Items']
    if len(config_records) != 1:
        v_error = "scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(
            config_records)
        raise ValueError(v_error)

    config_record = config_records[0]

    # Read RedShift_PROD Configuration
    # S3 bucket and folder information
    bucket_name = config_record['s3_bucket_name'].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                         AWS_REGION_NAME=AWS_REGION_NAME)
    output_bucket_name = config_record['s3_bucket_name'].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                                AWS_REGION_NAME=AWS_REGION_NAME)
    template_path = config_record['template_path']
    sftp_target_location = config_record['sftp_target_location']
    File_Name = f"EMEA Scorecard {previous_month_name} {previous_year}.xlsx"
    target_key_name = config_record['target_path']
    output_path = config_record['target_path']
    v_ssm_parameter_name = args['SSM_PARAMETER_NAME']
    v_ingestion_subject= config_record['ingestion_subject']
    v_data_source=config_record['source']
    v_glue_wf_name=config_record['wf_name']
    v_zone = config_record["processing_zone"]
    app_name = config_record["app_name"]
    secret_name = config_record["secret_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                      AWS_REGION_NAME=AWS_REGION_NAME)

    job_id = args['JOB_NAME']
    logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))

    job_run_id = get_running_job_id(job_id)
    logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))

    redshift_update_items['glue_redshift_job_id'] = job_id
    redshift_update_items['glue_redshift_job_run_id'] = job_run_id
    redshift_update_items['app_name'] = app_name
    redshift_update_items['glue_wf_name'] = v_glue_wf_name

    logger.info("{app_name}: Starting SSM Fetch".format(app_name=app_name))
    host, dbname, port = utility_modules.ssm_parameter_name(v_ssm_parameter_name)
    logger.info("{app_name}: Ending SSM Fetch".format(app_name=app_name))
    logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))
    username, password = utility_modules.get_secret(secret_name)
    logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))

    params_dict={'data_source': v_data_source,'ingestion_subject': v_ingestion_subject.lower(),'job_id': job_id,'job_run_id': job_run_id}
    metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(params_dict)
    logger.info(
        "{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(app_name=app_name,
                                                                                                          metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))

    response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
    # print("2: ",response_code)
    logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,
                                                                                           response_code=response_code))


    conn = psycopg2.connect(
        host=host,
        port=port,
        database=dbname,
        user=username,
        password=password
    )
    cur1 = conn.cursor()

    v_sql_query = config_record['sql_query']

    logger.info("{app_name}: CALLING source query {v_sql_query} in PG".format(app_name=app_name, v_sql_query=v_sql_query))
    cur1.execute(v_sql_query)
    result = cur1.fetchall()
    print(result)
    commit = 'commit'
    logger.info('commit:', commit)
    cur1.execute(commit)
    logger.info("{app_name}: Execution of Source Query {v_sql_query} is Done in PG".format(app_name=app_name,
                                                                                           v_sql_query=v_sql_query))
    cur1.close()

    try:
        template_object = s3.get_object(Bucket=bucket_name, Key=template_path)
        template_content = template_object['Body'].read()
        logger.info("{app_name}: Template File Read successfully".format(app_name=app_name))
    except Exception as e:
        print(f"Error reading the template file: {e}")

    workbook = load_workbook(filename=BytesIO(template_content))
    sheet = workbook.active

    query_result = pd.DataFrame(result)
    logger.info("{app_name}: Query Result converted into DataFrame".format(app_name=app_name))

    start_row = 3
    max_col = sheet.max_column
    for i, row in enumerate(dataframe_to_rows(query_result, index=False, header=False), start=start_row):
        for j in range(1, max_col):
            if j <= len(row):
                sheet.cell(row=i, column=j, value=row[j - 1])
    output = BytesIO()
    workbook.save(output)
    output.seek(0)

    try:
        v_target_s3_path = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
        logger.info("{app_name}: Partition value:{v_target_s3_path}".format(app_name=app_name,
                                                                            v_target_s3_path=v_target_s3_path))
        target_key = target_key_name + v_target_s3_path + File_Name
        s3.put_object(Bucket=output_bucket_name, Key=target_key, Body=output.getvalue())
        logger.info(
            "{app_name}: EMEA Scorecard file was successfully generated at {output_bucket_name}/{target_key}".format(
                app_name=app_name, output_bucket_name=output_bucket_name, target_key=target_key))
    except Exception as e:
        print(f"Error uploading file to the outbound location: {e}")

    try:
        logger.info("{app_name}: Started loading the file to the Citrix location".format(app_name=app_name))
        ftp_client = utility_modules.get_ftp_server_conn(v_env)
        logger.info(
            "{app_name}: Initialize FTP client completed - {ftp_client}".format(app_name=app_name, ftp_client=ftp_client))

        with NamedTemporaryFile() as tmp:
            temporary_filename = '/tmp/{}'.format(File_Name)
            s3.download_file(output_bucket_name, target_key, temporary_filename)
        logger.info("{app_name}: File downloaded to temporary location".format(app_name=app_name))

        with open(temporary_filename, 'rb') as f:
            ftp_client.storbinary(f'STOR {sftp_target_location}/{File_Name}', f)
        logger.info("{app_name}: File uploaded to Citrix location {sftp_target_location}".format(app_name=app_name,
                                                                                                 sftp_target_location=sftp_target_location))
    except Exception as e:
        print(f"Error uploading file to the citrix location: {e}")

except Exception as e:
    v_error = str(e)
    logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name, v_error=v_error))

if len(v_error) > 500:
    output_data_count=0
    try:
        v_error_short= v_error.split("Caused by:")[1].split("at ")[0]
    except Exception as e1:
        logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name,e=e1))
        try:
            v_error_short= v_error.split("Trace:")[1].split("Exception:")[1]
        except Exception as e2:
            logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name,e=e1))
            v_error_short=v_error[:500]
else:
    v_error_short=v_error

update_info_dict={'ID-Key':v_key_val,'raw_ingest_start_time':v_raw_ingest_start_time,'raw_folder_name': File_Name,'raw_ingest_errors':v_error_short}
response_code,attribute_changed_value = utility_modules.process_log_updation(update_info_dict,v_zone)
logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name,response_code=response_code,attribute_changed_value=attribute_changed_value))

if v_error != "":
    # utility_modules.message_content(redshift_update_items, v_error, v_layer_type,v_env)
    print("app_name", app_name)
    raise RuntimeError(
        "{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,
                                                                                               v_error=v_error))
############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,
                                                                                    v_config_key=v_config_key))