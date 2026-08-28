import logging
import sys

from awsglue.utils import getResolvedOptions

import datetime
import pandas as pd
import xlsxwriter
import openpyxl
import re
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


# specific row & column where quarters and regions lie respectively
ROW_OF_QUARTERS = 4
COLUMN_OF_REGIONS = 2

# list of regions in source file
regions_list = ['Worldwide', 'U.S.', 'ROW (WW-U.S.)', 'EMEA', 'Latin America', 'Japan',
                'APAC (EX. Japan)', 'APAC (In. Japan)', 'Canada', 'EEMEA', 'Europe']

# dictionaries used to extract quarters and regions with their indices
quarter_index = {}
region_index = {}

SHEET_NAME = 'Chart C'

# Variables
NUMBER_OF_MANUFACTURERS = 5  # total number of manufacturers + 1(for total sum)
NUMBER_OF_ATTRIBUTES = 4  # type of data('$-AD', 'Δ% AD', 'LC', 'Δ% LC')
metric_column_position = 4  # column of AD used to use as reference for others columns following it
region_column_position = 7  # row 7 is the first occurrence of regions

# Positions of headings in generated Excel sheet
REGION_COLUMN = 0  # column of regions
QUARTER_COLUMN = 1  # column of quarters
YEAR_COLUMN = 2  # column of year
MANUFACTURER_COLUMN = 3  # column of manufacturers

# list of all the columns
headings = ['Region', 'Quarter', 'Year', 'Manufacturer', '$-AD', 'Δ% AD', 'LC', 'Δ% LC']

# Define expected data types
expected_dtypes = {
    'Region': 'object',
    'Quarter': 'object',
    'Year': 'int32',
    'Manufacturer': 'object',
    '$-AD': 'float64',
    'Δ% AD': 'float64',
    'LC': 'float64',
    'Δ% LC': 'float64'
}
expected_max_length = {
    'Region': 17,
    'Manufacturer': 8
}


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


# used this method to set positions dynamically
def reset_position(position):
    return position


# Test 1
def empty_row(sheet_name, column_count):
    for row in range(1, ROW_OF_QUARTERS):
        for column in range(1, column_count + 1):
            if sheet_name.cell(row=row, column=column).value is None:
                continue
            else:
                return False
    return True


# Test 2
def empty_column(sheet_name, row_count):
    for row in range(1, row_count + 1):
        for column in range(1, COLUMN_OF_REGIONS):
            if sheet_name.cell(row=row, column=column).value is None or sheet_name.cell(row=row, column=column).value == 'Chart C':
                continue
            else:
                return False
    return True


# Test 3
def first_quarter_value(sheet_name):
    if sheet_name.cell(row=ROW_OF_QUARTERS, column=COLUMN_OF_REGIONS + 2).value == "Q1'17":
        return True
    else:
        return False


# Test 4
def quarter_value_pattern():
    pattern1 = r"([A-Z][A-Z]?[0-9]?)+'+[0-9]{2}|([A-Z][A-Z]?[0-9]?)+:+[0-9]{2}"  # for quarters
    for index, quarter in quarter_index.items():
        if re.match(pattern1, quarter_index[index]):
            continue
        else:
            return False
    return True


# Test 5
def manufacture_value_pattern(sheet_name, row_count):
    pattern2 = r"^[A-Za-z]+$|^[A-Za-z]+ $"  # for manufacturers
    for row in range(1, row_count + 1):
        manufacturer = sheet_name.cell(row=row, column=COLUMN_OF_REGIONS + 1).value
        if re.match(pattern2, str(manufacturer)) or manufacturer is None:
            continue
        else:
            return False
    return True


# Test 6
def valid_regions():
    for regions in region_index.values():
        if regions in regions_list:
            continue
        else:
            return False
    return True


# Function to validate individual values
def validate_value(value, expected_dtype):
    try:
        if expected_dtype == 'object':
            return isinstance(value, str)
        elif expected_dtype == 'int32':
            return pd.api.types.is_integer(value)
        elif expected_dtype == 'float64':
            return pd.api.types.is_float(value)
        else:
            return False
    except Exception as e:
        print(f"Validation error: {e}")
        return False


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
    v_output_file_name = config_record.get('output_file_name', 'chartC_pre_processing_out.csv')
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

                # Putting quarters and regions in dictionary with their indices
                fill_dict_quarter(column_count, sheet1)

                fill_dict_region(row_count, sheet1)

                # flag to check whether all the validations got passed or not
                job_validation_flag = False

                # Running Tests
                if empty_row(sheet1, column_count):
                    logger.info("{app_name}: PASSED: Number of empty rows are fine.".format(app_name=app_name))
                else:
                    logger.error("{app_name}: FAILED: Issue with number of empty rows.".format(app_name=app_name))
                    job_validation_flag = True

                if empty_column(sheet1, row_count):
                    logger.info("{app_name}: PASSED: Number of empty columns are fine.".format(app_name=app_name))
                else:
                    logger.error("{app_name}: FAILED: Issue with number of empty columns.".format(app_name=app_name))
                    job_validation_flag = True

                if first_quarter_value(sheet1):
                    logger.info("{app_name}: PASSED: Value of Quarters are starting from Q1'17".format(app_name=app_name))
                else:
                    logger.error("{app_name}: FAILED: Quarters are not starting at right value".format(app_name=app_name))
                    job_validation_flag = True

                if quarter_value_pattern():
                    logger.info("{app_name}: PASSED: Value of Quarters are correct.".format(app_name=app_name))
                else:
                    logger.error("{app_name}: FAILED: Value of Quarters seems wrong.".format(app_name=app_name))
                    job_validation_flag = True

                if manufacture_value_pattern(sheet1, row_count):
                    logger.info("{app_name}: PASSED: Value of Manufacturers are correct.".format(app_name=app_name))
                else:
                    logger.error("{app_name}: FAILED: Value of Manufacturers seems wrong.".format(app_name=app_name))
                    job_validation_flag = True

                if valid_regions():
                    logger.info("{app_name}: PASSED: Value of regions are correct.".format(app_name=app_name))
                else:
                    job_validation_flag = True

                # if any job_validator failed, then the program will raise exception
                if job_validation_flag:
                    raise ValueError("{app_name}: File validation failed. Check detailed error message in log file".format(app_name=app_name))

                temp_excel_file = '/tmp/chartC_pre_processing_out.xlsx'
                sheet_name = 'Sheet1'

                try:
                    # creating a new Excel file
                    workbook = xlsxwriter.Workbook(temp_excel_file)
                    sheet2 = workbook.add_worksheet(sheet_name)

                    # to write all the headings in 1st row of output excel
                    for heading in range(len(headings)):
                        sheet2.write(0, heading, headings[heading])

                    INC = 1  # used to increment rows
                    # to write records in the output excel
                    for index, quarter in quarter_index.items():
                        REGION_INC = reset_position(region_column_position)

                        for current_quarter in range(0, len(region_index)):
                            for current_region in range(NUMBER_OF_MANUFACTURERS):
                                # Writing quarter information
                                only_quarter = quarter_index[index][:2]  # retrieving first 2 digits
                                sheet2.write(INC, QUARTER_COLUMN, only_quarter)

                                # Writing year information
                                only_year = quarter_index[index][-2:]  # retrieving last 2 digits
                                sheet2.write(INC, YEAR_COLUMN, int(str('20' + only_year)))

                                # Writing Regions
                                sheet2.write(INC, REGION_COLUMN, region_index[REGION_INC])

                                # Writing Manufacturers
                                current_manufacturer = sheet1.cell(row=REGION_INC + current_region, column=COLUMN_OF_REGIONS + 1).value
                                if current_manufacturer is None:
                                    sheet2.write(INC, MANUFACTURER_COLUMN, "Combined")  # writing total sum of manufacturers
                                else:
                                    sheet2.write(INC, MANUFACTURER_COLUMN, current_manufacturer)
                                # Writing records of ('$-AD', 'Δ% AD', 'LC', 'Δ% LC')
                                AD1 = reset_position(metric_column_position)
                                for column in range(NUMBER_OF_ATTRIBUTES):
                                    cell_value = sheet1.cell(row=REGION_INC + current_region, column=index + column).value
                                    if cell_value in ['-']:  # replacing '-' with 0
                                        sheet2.write(INC, AD1, 0)
                                    else:
                                        sheet2.write(INC, AD1, cell_value)
                                    AD1 += 1  # incrementing to next column in table('$-AD', 'Δ% AD', 'LC', 'Δ% LC')

                                INC += 1  # incrementing to next row
                            REGION_INC += 6  # incrementing to next region

                    workbook.close()  # closing the workbook
                except Exception as e:
                    logger.error("{app_name}: Error in creating temporary Excel file {e}".format(app_name=app_name, e=e))
                    raise ValueError("{app_name}: Error in creating temporary Excel file {e}".format(app_name=app_name, e=e))

                # Validate each record
                logger.info("{app_name}: Record Validation:".format(app_name=app_name))
                df_to_write = pd.read_excel(temp_excel_file)

                bad_records_file_path = "/tmp/Bad_Records_"+str(current_ts.strftime('%Y-%m-%d'))+".txt"
                with open(bad_records_file_path, 'w') as file:

                    for index, row in df_to_write.iterrows():
                        for column, expected_dtype in expected_dtypes.items():

                            value = row[column]

                            # Handle numeric conversion for specific columns
                            if column in ['$-AD', 'Δ% AD', 'LC', 'Δ% LC']:
                                try:
                                    pd.to_numeric(value)
                                except ValueError:
                                    logger.info(f"{app_name}: Record:\n {row} - Column '{column}' - Value '{value}' | Type '{type(value).__name__}' does not match expected datatype '{expected_dtype}'\n")
                                    file.write(f"Record:\n {row} - Column '{column}' - Value '{value}' | Type '{type(value).__name__}' does not match expected datatype '{expected_dtype}'\n")

                            # General value validation
                            elif not validate_value(value, expected_dtype):
                                logger.info(f"{app_name}: Record:\n {row} - Column '{column}' - Value '{value}' | Type '{type(value).__name__}' does not match expected datatype '{expected_dtype}'\n")
                                file.write(f"Record:\n {row} - Column '{column}' - Value '{value}' | Type '{type(value).__name__}' does not match expected datatype '{expected_dtype}'\n")

                            # Length validation
                            if column in expected_max_length:
                                if len(str(value)) > expected_max_length[column]:
                                    logger.info(f"{app_name}: Record:\n {row} - Column '{column}' - Value '{value}' | Length '{len(value)}' exceeds expected length '{expected_max_length[column]}'\n")
                                    file.write(f"Record:\n {row} - Column '{column}' - Value '{value}' | Length '{len(value)}' exceeds expected length '{expected_max_length[column]}'\n")
                file.close()

                with open(bad_records_file_path, 'r') as file:
                    if file.readline():
                        v_recipient_email_list = [email.strip() for email in v_recipient_email.split(',')]
                        attachment_paths = [bad_records_file_path]
                        utility_modules.send_email_with_multiple_attachments(v_sender_email, v_recipient_email_list, v_subject, v_body_text, attachment_paths, AWS_REGION_NAME)
                        logger.info("{app_name}: Bad records file attachment email sent Successfully".format(app_name=app_name))
                        raise ValueError("{app_name}: File validation failed and bad records file attachment email has been sent".format(app_name=app_name))
                    else:
                        v_output_file = v_output_path + v_output_file_name
                        final_df_row_count = df_to_write.shape[0]
                        df_to_write.to_csv(v_output_file, encoding=v_output_file_encoding, index=False, sep=v_csv_separator, quoting=QUOTE_ALL, line_terminator='\r\n')
                        logger.info("{app_name}: Write to file {v_output_file} completed ".format(app_name=app_name, v_output_file=v_output_file))
                        process_update_items['process_file_name'] = v_output_file_name

                file.close()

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

