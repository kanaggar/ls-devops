import sys
from awsglue.utils import getResolvedOptions


## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
v_config_key = args['config_key']
print("config_key=", v_config_key)

import sys
import psycopg2
from awsglue.utils import getResolvedOptions
import datetime
import logging
import utility_modules
from pandas import read_sql
from openpyxl import load_workbook

args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'SSM_PARAMETER_NAME'])

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

country_cells_mapping = {
    'U.S.': ['D3','E3','F3','G3','D4','E4','F4','G4','D5','E5','F5','G5','D6','E6','F6','G6'],
    'OUS': ['D8','E8','F8','G8','D9','E9','F9','G9','D10','E10','F10','G10','D11','E11','F11','G11'],
    'Germany': ['D13','E13','F13','G13','D14','E14','F14','G14','D15','E15','F15','G15','D16','E16','F16','G16'],
    'France': ['D18','E18','F18','G18','D19','E19','F19','G19','D20','E20','F20','G20','D21','E21','F21','G21'],
    'Spain': ['D23','E23','F23','G23','D24','E24','F24','G24','D25','E25','F25','G25','D26','E26','F26','G26'],
    'Italy': ['D28','E28','F28','G28','D29','E29','F29','G29','D30','E30','F30','G30','D31','E31','F31','G31']
}

country_cells_mapping_prev_year = {
    'U.S.': ['B3','C3','B4','C4','B5','C5','B6','C6'],
    'OUS': ['B8','C8','B9','C9','B10','C10','B11','C11'],
    'Germany': ['B13','C13','B14','C14','B15','C15','B16','C16'],
    'France': ['B18','C18','B19','C19','B20','C20','B21','C21'],
    'Spain': ['B23','C23','B24','C24','B25','C25','B26','C26'],
    'Italy': ['B28','C28','B29','C29','B30','C30','B31','C31']
}


def update_cells_with_data(sheet, df):
    """Update Excel sheet cells with data from the DataFrame based on the mapping."""
    manufacturers = ['All','Abbott', 'Dexcom', 'Medtronic']
    fields = ['current_year', 'curr_yoy_growth','current_year_share','yoy_share_change']
    fields_prev_year = ['prev_year', 'prev_yoy_growth']
    
    for country, cells in country_cells_mapping_prev_year.items():
        for i, manufacturer in enumerate(manufacturers):
            print("i",i)
            for j, field in enumerate(fields_prev_year):
                print("j",j)
                print("fields",field)
                cell = cells[i * len(fields_prev_year) + j]
                print("Cell",cell)
                value = df[(df['region'] == country) & (df['manufacturer'] == manufacturer)]\
                    [field].iloc[0]
                print("Value",value)
                sheet[cell].value = value  

    for country, cells in country_cells_mapping.items():
        print("Country",country)
        print("Cells",cells)
        for i, manufacturer in enumerate(manufacturers):
            print("i",i)
            for j, field in enumerate(fields):
                print("j",j)
                print("fields",field)
                cell = cells[i * len(fields) + j]
                print("Cell",cell)
                value = df[(df['region'] == country) & (df['manufacturer'] == manufacturer)]\
                    [field].iloc[0]
                print("Value",value)
                sheet[cell].value = value   


def update_date_cells(sheet, max_date):
    """Update specific cells in the Excel sheet with formatted date information."""
    formatted_date = max_date.strftime('%b') + f" YTD '{max_date.strftime('%y')} Strips, MM"
    sheet['C2'].value = formatted_date
    sheet['I2'].value = formatted_date
    sheet['O2'].value = formatted_date


def clear_unused_cells(sheet):
    """Clear values in specific unused cells in the Excel sheet."""
    unused_cells = ['F3','G3','F8','G8','F13','G13','F18','G18','F23','G23','F28','G28','B7','C7','D7','E7','F7','G7','B12','C12','D12','E12','F12','G12','B17','C17','D17','E17','F17','G17','B22','C22','D22','E22','F22','G22','B27','C27','D27','E27','F27','G27']

    for cell in unused_cells:
        sheet[cell].value = None


def call_proc(v_config_key):
    ###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
    output_data_count = 0
    v_key_val, v_raw_ingest_start_time, v_zone, app_name = "NA", "NA", "NA", "NA"
    v_error = ""
    v_layer_type = "REDSHIFT_OUTBOUND"
    print("v_config_key :", v_config_key)
    redshift_update_items = {'id_key': v_config_key, 'glue_redshift_job_id': v_config_key,
                             'glue_redshift_job_run_id': 'NA', 'app_name': 'NA',
                            'glue_wf_name': 'NA', 'procedure_to_call': 'NA', 'target_table_name': 'NA'}

    ############################################################################################################################################
    v_env = args['ENV'].lower().strip()
    print("v_env=", v_env)

    try:
        AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)

        ######################################################################################################
        current_ts = datetime.datetime.now()
        current_ts_formatted = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        ######################################################################################################

        response = utility_modules.scan_dynamo_config_by_key(v_config_key)
        response_code = response['ResponseMetadata']['HTTPStatusCode']
        if response_code != 200:
            raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))

        config_records = response['Items']
        if len(config_records) != 1:
            raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(
                    config_records))

        config_record = config_records[0]
        app_name = config_record["app_name"]

        try:
            v_glue_wf_name = config_record['glue_wf_name']
        except Exception:
            v_glue_wf_name = "NA"

        job_id = args['JOB_NAME']
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))

        job_run_id = utility_modules.get_glue_job_run_id(job_id)
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))

        redshift_update_items['glue_redshift_job_id'] = job_id
        redshift_update_items['glue_redshift_job_run_id'] = job_run_id
        redshift_update_items['app_name'] = app_name
        redshift_update_items['glue_wf_name'] = v_glue_wf_name

        v_query = config_record["query"]
        v_input_file = config_record["input_file"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        v_output_path = config_record["base_s3_output_path"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        v_sender_email = config_record["sender_email"]
        v_recipient_email = config_record["recipient_email"]
        v_subject = config_record["subject"].format(ENV=ENV.upper(), job_name=job_id)
        v_body_text = config_record["body_text"].format(job_name=job_id)
        secret_name = config_record["secret_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        v_data_source = config_record["source"]
        v_ingestion_subject = config_record["ingestion_subject"]

        v_zone = config_record["processing_zone"]

        logger.info("{app_name}: Starting the pyshell Job in Glue".format(app_name=app_name))

        logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))
        username, password = utility_modules.get_secret(secret_name)
        logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))

        logger.info("{app_name}: Starting SSM Fetch".format(app_name=app_name))
        v_ssm_parameter_name = args['SSM_PARAMETER_NAME']
        host, dbname, port = utility_modules.ssm_parameter_name(v_ssm_parameter_name)
        logger.info("{app_name}: Ending SSM Fetch".format(app_name=app_name))
        ######################################################################################################

        v_key_val = "{}-{}-{}".format(v_data_source, v_ingestion_subject.lower(), current_ts_formatted)
        logger.info("{app_name}: v_key_val=[{v_key_val}]".format(app_name=app_name, v_key_val=v_key_val))

        params_dict = {'data_source': v_data_source, 'ingestion_subject': v_ingestion_subject.lower(), 'job_id': job_id,
                       'job_run_id': job_run_id}
        metadata_initial_insert_dict_formed, v_key_val, v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(params_dict)
        logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(
            app_name=app_name, metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))

        response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
        logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name, response_code=response_code))
        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################

        v_error = ""
        print("host=", host)
        print("port=", port)
        print("dbname=", dbname)
        print("username=", username)
        conn = psycopg2.connect(
            host=host,
            port=port,
            database=dbname,
            user=username,
            password=password
        )

        logger.info("{app_name}: Loading template workbook {v_input_file}".format(app_name=app_name, v_input_file=v_input_file))
        bucket_name, s3_key = utility_modules.extract_s3_info(v_input_file)
        local_file_path = utility_modules.download_from_s3(bucket_name, s3_key)
        wb = load_workbook(local_file_path)
        sheet = wb.active

        logger.info("{app_name}: Executing query {v_query}".format(app_name=app_name, v_query=v_query))
        df = read_sql(v_query, conn)
        print(df)

        logger.info("{app_name}: Updating cells with data".format(app_name=app_name))
        update_cells_with_data(sheet, df)
        # logger.info("{app_name}: Updating date cells".format(app_name=app_name))
        # update_date_cells(sheet, df['date'].max())
        logger.info("{app_name}: Clearing unused cells".format(app_name=app_name))
        clear_unused_cells(sheet)
        # query=
        curr_year_value=read_sql("select max(year) as year from rdb.stg_mo_bbc_cgm_inputdata",conn)
        curr_qtr_value=read_sql("select max(qtr) as qtr from rdb.stg_mo_bbc_cgm_inputdata where year=(select max(year) as year from rdb.stg_mo_bbc_cgm_inputdata)",conn)
        prev_year_value = read_sql("select cast(max(year)-1 as int) as year from rdb.stg_mo_bbc_cgm_inputdata",conn)
        year_str = curr_year_value['year'].iloc[0]
        qtr_str = curr_qtr_value['qtr'].iloc[0]
        prev_yr_str= prev_year_value['year'].iloc[0]
        curr_year_str=f"{year_str} {qtr_str} YTD"
        print(curr_year_str)
        sheet['D1'].value =  curr_year_str
        sheet['B1'].value= f"{prev_yr_str} Full Year"
        

        """Generate the output file path based on the maximum date in the DataFrame."""
        print("Completed")
        max_date = datetime.datetime.now()
        report_file_name = f"{max_date.strftime('%Y')} {max_date.strftime('%m')} YTD CGM Cheat Sheet.xlsx"
        local_output_file = f"/tmp/{report_file_name}"  # Temporary local path for saving the workbook
        wb.save(local_output_file)

        bucket_name, s3_key = utility_modules.extract_s3_info(v_output_path)
        utility_modules.upload_to_s3(local_output_file, bucket_name, s3_key+report_file_name)
        logger.info("{app_name}: Uploaded {local_output_file} file to {v_output_path}".format(app_name=app_name, local_output_file=local_output_file, v_output_path=v_output_path))

        v_recipient_email_list = [email.strip() for email in v_recipient_email.split(',')]
        attachment_paths = [local_file_path, local_output_file]
        utility_modules.send_email_with_multiple_attachments(v_sender_email, v_recipient_email_list, v_subject, v_body_text, attachment_paths, AWS_REGION_NAME)
        logger.info("{app_name}: Mail sent Successfully".format(app_name=app_name))

        conn.close()
        logger.info("{app_name}: Closing the connection, Finishing the pyshell Job".format(app_name=app_name))
        output_data_count = -1

    except Exception as e:
        v_error = str(e)
        v_output_path = ""
        output_data_count = 0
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

    v_raw_folder_name = v_output_path
    update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                        'raw_folder_Name': v_raw_folder_name, 'raw_ingest_errors': v_error_short,
                        'raw_data_count': output_data_count}
    response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_zone)
    logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(
            app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))

    if v_error != "":
        utility_modules.message_content(redshift_update_items, v_error, v_layer_type, v_env)
        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,
                                                                                                   v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,
                                                                                        v_config_key=v_config_key))




call_proc(v_config_key)