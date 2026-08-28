import logging
import sys
import datetime

from awsglue.utils import getResolvedOptions

import pandas as pd
import xlsxwriter
import openpyxl
import re
import utility_modules
from csv import QUOTE_ALL

args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
v_config_key = args['config_key']

logger = logging.getLogger()
logger.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


v_env = args['ENV'].lower().strip()
logger.info("Environment = {v_env}".format(v_env=v_env))
AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)
response = utility_modules.scan_dynamo_config_by_key(v_config_key)
response_code = response['ResponseMetadata']['HTTPStatusCode']
if response_code != 200:
    raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))

config_records = response['Items']
if len(config_records) != 1:
    raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))

config_record = config_records[0]
v_flag_us = config_record["flag_us"]

if v_flag_us == 'Y':
    ROW_OF_QUARTERS = 4
    regions_list = ['U.S.','OUS']
    region_column_position = 6
    SHEET_NAME = 'CLIENT- U.S. OUS'
else:
    ROW_OF_QUARTERS= 6
    regions_list = ['Germany', 'France', 'Spain', 'Italy']
    region_column_position = 8
    SHEET_NAME = 'CLIENT- DE FR SP IT'


COLUMN_OF_REGIONS = 2
# dictionaries used to extract quarters and regions with their indices
quarter_index = {}
region_index = {}

#--------------------------------------------------------ASK--------------------------------------------------------
NUMBER_OF_MANUFACTURERS = 3  # total number of manufacturers + 1(for total sum)
NUMBER_OF_MEASURES=2
NUMBER_OF_ATTRIBUTES = 1  # type of data('$-AD', 'Δ% AD', 'LC', 'Δ% LC')
metric_column_position = 5  # column of AD used to use as reference for others columns following it

# Positions of headings in generated Excel sheet
REGION_COLUMN = 1  # column of regions
QUARTER_COLUMN = 3  # column of quarters
MEASURE_COLUMN = 0  # column of year
MANUFACTURER_COLUMN = 2
VALUE_COLUMN=5
YEAR_COLUMN=4

headings = ['Measure', 'Region', 'Manufacturer', 'Quarter','Year','Value']

def get_file_to_read(app_name, record):
    v_raw_folder_name = record["raw_folder_name"]
    if v_raw_folder_name == '':
        logger.info("{app_name}: Job will not continue as source folder is not specified. Check raw_folder_name in process log entry.".format(app_name=app_name))
        raise ValueError("Job will not continue as source folder is not available. Check raw_folder_name in process log entry")

    v_raw_file_name = record['raw_file_name']
    if v_raw_file_name == '':
        logger.info("{app_name}: Job will not continue as source file name is not specified. Check raw_file_name in process log entry.".format(app_name=app_name))
        raise ValueError("Job will not continue as source file name is not available. Check raw_file_name in process log entry")

    if not v_raw_folder_name.startswith('s3://'):
        v_raw_folder_name = 's3://' + v_raw_folder_name

    file_to_read = "{}{}".format(v_raw_folder_name, v_raw_file_name)
    logger.info("{app_name}: source file to read :{file_to_read}".format(app_name=app_name, file_to_read=file_to_read))

    return file_to_read

def fill_dict_quarter(column_count, sheet_name):
    for i in range(1, column_count + 1):
        if sheet_name.cell(row=ROW_OF_QUARTERS, column=i).value is None:
            continue
        else:
            quarter_index[i] = sheet_name.cell(row=ROW_OF_QUARTERS, column=i).value

def fill_dict_region(row_count, sheet1):
    for i in range(1, row_count + 1):
        if sheet1.cell(row=i, column=COLUMN_OF_REGIONS).value is None:
            continue
        else:
            region_index[i] = sheet1.cell(row=i, column=COLUMN_OF_REGIONS).value



def replace_values(text):
    replacements = {
      "Total Revenue ($M)": "AD",
      "Total Revenue ($M and €M)": "AD",
      "Total Revenue": "AD",
      "CGM Installed Base": "IB"
    }
    
    for old_value, new_value in replacements.items():
        text = text.replace(old_value, new_value)
    
    return text

def excel2csv_processing(v_config_key):

    job_id = args['JOB_NAME']
    logger.info("JOB_ID={job_id}".format(job_id=job_id))
    
    current_ts = datetime.datetime.now()
    v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day

    v_process_start_time = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    logger.info("current_ts_formatted = {v_process_start_time}".format(v_process_start_time=v_process_start_time))

    app_name = config_record["app_name"]
    logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))

    job_run_id = utility_modules.get_glue_job_run_id(job_id)
    logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))

    v_data_source = config_record["source"]
    v_ingestion_subject = config_record["ingestion_subject"]
    v_output_file_name = config_record.get('output_file_name', 'cgm_cheatsheet_preprocessing.csv')
    v_zone = config_record["processing_zone"]
    v_starting_zone = v_zone

    if v_starting_zone.lower() == 'process_start':
        v_end_zone = 'process_end'
    else:
        v_end_zone = v_zone

    v_base_s3_output_path = config_record["base_s3_output_path"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
    v_output_s3_folder = config_record['output_folder']
    v_process = config_record["process_pickup_location"]
    v_sender_email = config_record["sender_email"]
    v_recipient_email = config_record["recipient_email"]
    v_subject = config_record["subject"].format(ENV=ENV.upper(), job_name=job_id)
    v_body_text = config_record["body_text"].format(job_name=job_id)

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
    print(v_key_val_pattern)

    response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)
    logger.info("{app_name}: scan_process_log response_code: {response_code} ".format(app_name=app_name,response_code=response_code))

    fetched_records_count = len(records)
    logger.info("{app_name}: Number of config records fetched = {fetched_records_count}".format(app_name=app_name,fetched_records_count=fetched_records_count))

    if fetched_records_count > 0:
        # need to pick up the latest record
        latest_record = records[0]  # by default 1st record
        if fetched_records_count > 1:
            latest_record = max(records, key=lambda x: x['raw_ingest_start_time'])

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

                bucket_name, s3_key = utility_modules.extract_s3_info(file_to_read)
                local_file_path = utility_modules.download_from_s3(bucket_name, s3_key)

                worksheet = openpyxl.load_workbook(local_file_path)
                sheet1 = worksheet[SHEET_NAME]

                # To store max row and column
                column_count = sheet1.max_column
                row_count = sheet1.max_row
                print("row_count",row_count)
                print("column_count",column_count)

                # Putting quarters and regions in dictionary with their indices
                fill_dict_quarter(column_count, sheet1)

                fill_dict_region(row_count, sheet1)

                temp_excel_file = '/tmp/cgm_cheatsheet_out.xlsx'
                sheet_name = 'sheet1'
                if v_flag_us == 'Y':
                    updated_region_index = {k: v for k, v in region_index.items() if k not in [1, 3, 19]}
                else:
                    updated_region_index = {k: v for k, v in region_index.items() if k not in [1, 2]}
                print("Region_Index", region_index)
                Updated_quarter_Index = {k: v for k, v in quarter_index.items() if '$' in v}
                print("Updated_Quarter_Index", Updated_quarter_Index)


                workbook = xlsxwriter.Workbook(temp_excel_file)
                sheet2 = workbook.add_worksheet(sheet_name)

                # to write all the headings in 1st row of output excel
                for heading in range(len(headings)):
                    sheet2.write(0, heading, headings[heading])

                INC = 1  # used to increment rows
                flag_1 = 0
                COLUMN_OF_VALUES=5
                for index, quarter in Updated_quarter_Index.items():
                    REGION_INC = region_column_position
                    if flag_1 >= 1:
                        if v_flag_us == 'Y':
                            COLUMN_OF_VALUES += 3
                        else:
                            COLUMN_OF_VALUES += 4
                    flag_1 += 1

                    for current_quarter in range(0, len(updated_region_index)):
                        current_region_1 = 0
                        curr_meas = 0
                        flag = 0
                        flag_2 = 0
                        for current_region in range(NUMBER_OF_MANUFACTURERS):
                            # Writing quarter information
                            if flag >= 1:
                                current_region_1 += 3
                            flag += 1

                            if flag_2 >= 1:
                                curr_meas += 3
                            flag_2 += 1
                            for current_meas in range(NUMBER_OF_MEASURES):
                                print("REGION_INC_MEASURE", REGION_INC)
                                curr_measure = curr_meas + current_meas
                                print("Current_REGION_MEASURE", curr_measure)
                                current_measure = sheet1.cell(row=REGION_INC + 3 + curr_measure + 1,
                                                              column=COLUMN_OF_REGIONS + 2).value
                                current_measure = replace_values(current_measure)
                                print("Current_Measure", current_measure)
                                if current_measure is None:
                                    sheet2.write(INC, MEASURE_COLUMN,
                                                 "Combined")  # writing total sum of manufacturers
                                else:
                                    sheet2.write(INC, MEASURE_COLUMN, current_measure)
                                print("REGION_INC_VALUE", REGION_INC)
                                print("Current_REGION_VALUE", curr_measure)
                                print("Column_values", COLUMN_OF_VALUES)
                                current_value = sheet1.cell(row=REGION_INC + 3 + curr_measure + 1,
                                                            column=COLUMN_OF_VALUES).value
                                print("Current_Value", current_value)
                                if current_value is None:
                                    sheet2.write(INC, VALUE_COLUMN, 0)
                                else:
                                    sheet2.write(INC, VALUE_COLUMN, current_value)

                                # Writing quarter information
                                only_quarter = quarter_index[index][:2]  # retrieving first 2 digits
                                only_year = '20'+quarter_index[index][3:5]
                                quarter = only_quarter
                                print("Quarter", quarter)
                                sheet2.write(INC, QUARTER_COLUMN, quarter)
                                sheet2.write(INC, YEAR_COLUMN, only_year)
                                sheet2.write(INC, REGION_COLUMN, region_index[REGION_INC])

                                current_manufacturer = sheet1.cell(row=REGION_INC + 3 + current_region_1,
                                                                   column=COLUMN_OF_REGIONS + 1).value
                                print(current_manufacturer)

                                if current_manufacturer is None:
                                    sheet2.write(INC, MANUFACTURER_COLUMN,
                                                 "Combined")  # writing total sum of manufacturers
                                else:
                                    sheet2.write(INC, MANUFACTURER_COLUMN, current_manufacturer)

                                INC += 1  # incrementing to next row
                        REGION_INC += 16

                workbook.close()  # closing the workbook
                v_output_file = v_output_path + v_output_file_name
                df_to_write = pd.read_excel(temp_excel_file)
                df_to_write['load_date'] = datetime.datetime.now().strftime('%Y-%m-%d')
                df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False,sep=v_csv_separator, quoting=QUOTE_ALL, line_terminator='\r\n' )
                logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))

                process_update_items['src_file_name'] = file_to_read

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
    
print("Calling Function")
excel2csv_processing(v_config_key)