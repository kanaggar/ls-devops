import logging
import sys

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


def create_output_dataframe_for_presto_file(file):
    df = pd.read_excel(file)
    # df['Customer Unique Code'] = df['Customer Unique Code'].replace(['-', 0],'')
    df['Sales Person ID'] = df['Sales Person ID'].replace(['-', 0], '').astype('string')
    df.iloc[:, 0:25] = df.iloc[:, 0:25].replace(['-', 0], '')
    return df


def create_output_dataframe_for_target_file(file):
    df = pd.read_excel(file, header=1)

    df.columns = df.columns.astype(str).str.strip().str.lower()
    a = pd.concat([df[['region', 'sub-region', 'abm ter', 'territory', 'rep_id', 'rep_name', 'role', 'level',
                       'calls_per_day_tgt', 'remote_calls_tgt', 'hp_tgt']]] * 12).sort_index().reset_index().drop('index', axis=1)
    # ACTIVE REP FLAG
    year = extract_year_from_file(file)

    df1 = df.loc[:, f'{year}-01-01 00:00:00':f'{year}-12-01 00:00:00'].T
    df2 = pd.Series(df1.values.ravel('F'))
    a['active_rep'] = df2

    # No of Territories
    df1 = df.loc[:, f'{year}-01-01 00:00:00.1':f'{year}-12-01 00:00:00.1'].T
    df2 = pd.Series(df1.values.ravel('F'))
    a['no_of_terr'] = df2

    # ttl_call_capacity
    df1 = df.loc[:, f'{year}-01-01 00:00:00.2':f'{year}-12-01 00:00:00.2'].T
    df2 = pd.Series(df1.values.ravel('F'))
    a['ttl_call_capacity'] = df2

    # tgt_dif_jan
    df1 = df.loc[:, f'{year}-01-01 00:00:00.3':f'{year}-12-01 00:00:00.3'].T
    df2 = pd.Series(df1.values.ravel('F'))
    a['tgt_dif'] = df2

    df1 = df.loc[:, f'{year}-01-01 00:00:00.4':f'{year}-12-01 00:00:00.4'].T
    df2 = pd.Series(df1.values.ravel('F'))
    a['tgt_meters_allocated'] = df2

    df1 = df.loc[:, f'{year}-01-01 00:00:00.5':f'{year}-12-01 00:00:00.5'].T
    df2 = pd.Series(df1.values.ravel('F'))
    a['tgt_sellout_strip_value'] = df2

    a['month'] = [i.strftime('%Y-%m-%d') for i in \
                  pd.date_range(f'{year}-01-01', f'{int(year) + 1}-01-01', freq='1M') - pd.offsets.MonthBegin(1)] * (
                     int(len(a) / 12))

    df = a[['month', 'region', 'sub-region', 'abm ter', 'territory', 'rep_id', 'rep_name', 'role', 'level',
            'calls_per_day_tgt', 'remote_calls_tgt', 'active_rep', 'no_of_terr', 'ttl_call_capacity', 'tgt_dif',
            'tgt_meters_allocated', 'tgt_sellout_strip_value', 'hp_tgt']]
    df.replace([np.inf, -np.inf, np.nan, ''], 0, inplace=True)
    df.iloc[:, 5] = df.iloc[:, 5].astype(str).replace('\.0', '', regex=True)
    df.iloc[:, 11:13] = df.iloc[:, 11:13].astype(int)
    df.iloc[:, :9] = df.iloc[:, :9].replace(['0', '-'], '')
    return df


def create_output_dataframe_for_retailing_file(file):
    df = pd.read_excel(file)
    df["output"] = df["YEAR"].astype(str) + df["MONTH"]
    df['output'] = df['output'].str.strip()
    # Convert date string to datetime format
    df['period'] = pd.to_datetime(df['output'], format='%Y%b')
    df = df.drop(['YEAR', 'output', 'MONTH'], axis=1)
    first_column = df.pop('period')
    df.insert(0, 'period', first_column)
    #       df = df.reindex(columns=['date','Region','Sub-Region','CUSTOMER_NAME','CUSTOMER_CODE','STATE','ITEM _DESC','ITEM CODE','EMPLOYEE_ NAME','EMP CODE','TRADE QTY','RATE','TRADE VALUE','SPECIAL RATE QTY SOLD','SPECIAL RATE VALUE','PRODUCT RETURN','PRODUCT REPLACEMENT','SUB DEALER NAME','HOSPITAL NAME','Hospital / Sub Dealer Code','CNDN AMOUNT','ZERO QTY','ZERO VALUE','NET TOTAL QTY FOR METERS AWARDS','NET TOTAL QTY','NET TOTAL VALUE (INR) EXCEPT SRILANKA(LKR)','NET TOTAL VALUE (USD)','NET TOTAL VALUE (INR)','RETAILING FOR','Amt ''000','Customer Type','ABM/BDM Territory','Product Type','Meter /Strip','Sub-Region Territory','Data Source','EMPLOYEE_ NAME_As per Master','Designation','Description as per Sell in Sell out','SISO Remark'])
    df.iloc[:, 0:18] = df.iloc[:, 0:18].replace(['-', 0], '')
    df.iloc[:, 18:38] = df.iloc[:, 18:38].replace(['-'], '')
    return df


def create_output_dataframe_for_universe_file(file):
    df = pd.read_excel(file)
    df.iloc[:, 0:15] = df.iloc[:, 0:15].replace(['-', 0], '')
    return df


def create_output_dataframe_for_coaching_file(file):
    df = pd.read_excel(file)
    df.iloc[:, 0:11] = df.iloc[:, 0:11].replace(['-', 0], '')
    return df


def create_output_dataframe_for_territory_file(file):
    df = pd.read_excel(file)
    df.iloc[:, 1:19] = df.iloc[:, 1:19].replace(['-', 0], '')
    return df


def excel2csv_processing(v_config_key):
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
    v_output_file_name = config_record.get('output_file_name', 'output.csv')
    v_zone = config_record["processing_zone"]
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

                df_to_write = get_output_df(file_to_read)
                if df_to_write is not None:
                    # add new column
                    df_to_write["input_file_name"] = file_to_read
                    v_output_file = v_output_path + v_output_file_name
                    final_df_row_count = df_to_write.shape[0]
                    df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL, line_terminator='\r\n')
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


def get_output_df(file_to_read):
    df_to_write = None
    if file_to_read is not None:
        if 'Coaching' in file_to_read:
            df_to_write = create_output_dataframe_for_coaching_file(file_to_read)
        elif 'IN_TGT' in file_to_read:
            df_to_write = create_output_dataframe_for_target_file(file_to_read)
        elif 'Retailing' in file_to_read:
            df_to_write = create_output_dataframe_for_retailing_file(file_to_read)
        elif 'Territory' in file_to_read:
            df_to_write = create_output_dataframe_for_territory_file(file_to_read)
        elif 'Presto' in file_to_read:
            df_to_write = create_output_dataframe_for_presto_file(file_to_read)
        elif 'Universe' in file_to_read:
            df_to_write = create_output_dataframe_for_universe_file(file_to_read)

    return df_to_write

