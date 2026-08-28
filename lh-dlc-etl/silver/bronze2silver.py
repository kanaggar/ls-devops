import logging
import sys
from boto3 import client
from awsglue.utils import getResolvedOptions

import datetime
import pandas as pd
import utility_modules
from csv import QUOTE_ALL
import numpy as np

args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])

logger = logging.getLogger()
logger.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


def extract_year_from_file(file):
    file_name = file.split('/')[-1]
    return file_name.split('_')[2]

def bronze_bucket2silver_bucket(v_config_key):
    v_env = args['ENV'].lower().strip()
    logger.info("Environment = {v_env}".format(v_env=v_env))

    job_id = args['JOB_NAME']
    logger.info("JOB_ID={job_id}".format(job_id=job_id))

    AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)

    current_ts = datetime.datetime.now()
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
    v_output_file_name = config_record.get('output_file_name')
    v_zone = config_record["processing_zone"]
    v_output_file_encoding = config_record['output_file_encoding']
    v_csv_separator = config_record['csv_separator']
    v_output_file_name = config_record.get('output_file_name', 'output.csv')


    v_starting_zone = v_zone

    if v_starting_zone.lower() == 'rds_start':
        v_end_zone = 'rds_end'
    elif v_starting_zone.lower() == 'process_start':
        v_end_zone = 'process_end'
    else:
        v_end_zone = v_zone

    v_base_s3_output_path = config_record["base_s3_output_path"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
    v_output_s3_folder = config_record['output_folder']
    v_process = config_record["RDS_pickup_location"]

    v_wf_name = config_record["wf_name"].format(ENV=ENV)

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

        # create output file path
        v_dynamic_s3_folder = "year={}/month={}/day={}/".format(v_year, v_month, v_day)
        v_final_s3_folder = "{}{}".format(v_output_s3_folder, v_dynamic_s3_folder)
        v_output_path = "{}/{}".format(v_base_s3_output_path, v_final_s3_folder)
        logger.info("{app_name}: Output file will be written to: {v_output_path}".format(app_name=app_name,v_output_path=v_output_path))

        process_update_items['process_folder_name'] = v_output_path

        # get source file to read
        file_to_read = get_file_to_read(app_name, latest_record)

        final_df_row_count = 0
        if file_to_read is None:
            logger.info("{app_name}: Job will not continue as source file path not available. Check process log entry record={record}".format(app_name=app_name, record=latest_record))
            raise ValueError("Job will not continue as source file path not available. Check process log entry record={record}".format(record=latest_record))
        else:
            logger.info("{app_name}: Source data would be read from: {file_to_read}".format(app_name=app_name, file_to_read=file_to_read))
            try:
                logger.info("{app_name}: Starting S3 data Fetch".format(app_name=app_name))
                process_update_items['src_file_name'] = file_to_read

                df_to_write,output_file_full_name = get_output_df(file_to_read,v_output_path,v_base_s3_output_path,v_output_file_encoding,v_csv_separator)
                if df_to_write is not None:
                    # # add new column
                    # df_to_write["input_file_name"] = file_to_read
                    v_output_file = v_output_path + v_output_file_name
                    # final_df_row_count = df_to_write.shape[0]
                    # df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL, line_terminator='\r\n')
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
        if file_to_read.split(".")[-1] in ['xls', 'xlsx']:
            v_process_folder_name = output_file_full_name
        else:
            v_process_folder_name = v_base_s3_output_path + "/" + file_to_read.replace("s3://", "").split("/", 1)[1]
        print("v_process_folder_name:",v_process_folder_name)
        v_process_data_count = final_df_row_count

        record = latest_record
        v_key_val = record["ID-Key"]
        v_raw_ingest_start_time = record["raw_ingest_start_time"]
        update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                            'raw_folder_name': record['raw_folder_name'],
                            'glue_process_job_id': job_id, 'glue_process_job_run_id': job_run_id,
                            'process_folder_name': v_process_folder_name, 'process_error': v_error_short,
                            'process_file_name': v_output_file_name,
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


def get_output_df(file_to_read,v_output_path,v_base_s3_output_path,v_output_file_encoding,v_csv_separator):
    # Remove the "s3://" prefix and split the remaining string by "/"
    print('file_to_read: ', file_to_read)
    s3_components = file_to_read.replace("s3://", "").split("/", 1)

    # The first part is the bucket name, and the second part is the key
    source_bucket = s3_components[0]
    source_key = s3_components[1]

    print("Source Bucket:", source_bucket)
    print("Source Key:", source_key)

    # Remove the "s3://" prefix and split the remaining string by "/"
    #s3_components_output = v_output_path.replace("s3://", "").split("/", 1)

    # The first part is the bucket name, and the second part is the key
    destination_bucket = v_base_s3_output_path.replace("s3://", "")
    #menna
    destination_key = s3_components[1]
    csv_destination_key = destination_key.split(".")[0]+".csv"
    print("Destination Bucket:", destination_bucket)
    print("Destination Key:", destination_key)
    print("CSV Destination Key:", csv_destination_key)


    df_to_write = None
    if file_to_read is not None:
        #FIELD TARGET LIST
        v_output_file=''
        try:
            if file_to_read.split(".")[-1] in ['xls', 'xlsx']:
                if 'Roster_Consolidated' in file_to_read:
                    df_to_write= pd.read_excel(file_to_read,na_values=[], keep_default_na=False)
                else:
                    df_to_write =  pd.read_excel(file_to_read)
                v_output_file ="s3://" + destination_bucket+"/" + csv_destination_key
                print("v_output_file:", v_output_file)
                if "Skill_mapping" in v_output_file:
                    int_columns = ['media_type']
                    df_to_write['media_type'] = df_to_write['media_type'].astype('Int64')
                    df_to_write['Site'] = df_to_write['Site'].fillna('N/A')
                    df_to_write['Country'] = df_to_write['Country'].fillna('N/A')
                    df_to_write['Language'] = df_to_write['Language'].fillna('N/A')
                    df_to_write['Region'] = df_to_write['Region'].fillna('N/A')
                    #df_to_write[int_columns] = df_to_write[int_columns].apply(pd.to_numeric, errors='coerce')
                    #df_to_write[int_columns] = df_to_write[int_columns].astype('Int64')

                    #df_to_write[int_columns] = df_to_write[int_columns].apply(pd.to_numeric, errors='coerce').astype('Int64')
                if 'Roster_Consolidated' in v_output_file:
                    df_to_write = df_to_write.applymap(lambda x: x.strip() if isinstance(x, str) else x)
                #    df_to_write['First Name'] = df_to_write['First Name'].str.strip()
    
                print("df details")
                print(df_to_write.head())
                print(df_to_write.columns)
                print(df_to_write.dtypes)
     
                df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator)
            elif 'FIELD_TARGET_LIST' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            #Symphony TRx
            elif 'MM_PP_PRODUCT' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'MM_PP_DEMO' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'MM_PP_DATA' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'MM_PP_CTRL' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'MM_PP_PLANXREF_01' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'MM_PP_PLANXREF_02' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            #Symphony NBRx
            elif 'WW_RBD3_APLD_CTRL_UNPRJ' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'WW_RBD3_DATA' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'WW_RBD3_DATA_CTRL' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'WW_RBD3_DATA_UNPRJ' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'WW_RBD3_PLANXREF' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'WW_RBD3_PRESCR_DEMO' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'WW_RBD3_PRODUCT' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'WW_RBD3_REASSIGN' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'WW_RBD3_SOB' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'WW_RBD3_SWITCH_ADD_UNPRJ' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            #PPPP Override
            elif 'FORMULARY_OVERRIDES_UPDATED' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            #SFE USA
            elif 'PROPOSED PAYER ALIGNMENT' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'BGM TERRITORY' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'CGM' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'LIFESCAN_VEEVA' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'TELESALES CALLS' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'SALES' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'SAMPLE' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'FIELD_NON_TARGET_LIST' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            #Essbase
            elif 'ENTITYHIERARCHY' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'JDE SKU_ESSBASE MAPPINGS' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'NTS KPI ACTUALS AS REPORTED' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'NTS KPI ACTUALS CONSTANT' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'NTS KPI PLAN' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'PRODUCTHIERARCHY' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'UNITS KPI ACTUALS' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            elif 'UNITS KPI PLAN' in file_to_read.upper():
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)
            else:
                #menna                
            #raise ValueError("File not present in the Source Location file_to_read = {}".format(file_to_read))
                logger.info("It is an extra file:{file_to_read} ".format(file_to_read=file_to_read))
                df_to_write = copy_s3_file(source_bucket, source_key, destination_bucket, destination_key)

        except Exception as e:
            raise ValueError(f"Error copying file: {e}")
            #raise ValueError("File not present in the Source Location file_to_read = {}".format(file_to_read))

    return df_to_write, v_output_file

def copy_s3_file(source_bucket, source_key, destination_bucket, destination_key):
    """
    Copy a file from one S3 path to another.

    Args:
    - source_bucket (str): The name of the source bucket.
    - source_key (str): The key of the source file.
    - destination_bucket (str): The name of the destination bucket.
    - destination_key (str): The key of the destination file.
    """
    # Initialize the S3 client
    s3 = client('s3')

    # Copy object
    try:
        copy_source = {'Bucket': source_bucket, 'Key': source_key}
        s3.copy_object(CopySource=copy_source, Bucket=destination_bucket, Key=destination_key)
        print(f"File copied from s3://{source_bucket}/{source_key} to s3://{destination_bucket}/{destination_key}")
    except Exception as e:
        print(f"Error copying file: {e}")