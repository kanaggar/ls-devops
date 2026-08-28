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
    'WW': ['C4', 'D4', 'E4', 'F4', 'C5', 'D5', 'E5', 'F5', 'C6', 'D6', 'E6', 'F6', 'C7', 'D7', 'E7', 'F7', 'C8', 'D8',
           'E8', 'F8', 'C9', 'D9', 'E9', 'F9'],
    'US': ['C11', 'D11', 'E11', 'F11', 'C12', 'D12', 'E12', 'F12', 'C13', 'D13', 'E13', 'F13', 'C14', 'D14', 'E14',
           'F14', 'C15', 'D15', 'E15', 'F15', 'C16', 'D16', 'E16', 'F16'],
    'FRANCE': ['C18', 'D18', 'E18', 'F18', 'C19', 'D19', 'E19', 'F19', 'C20', 'D20', 'E20', 'F20', 'C21', 'D21', 'E21',
               'F21', 'C22', 'D22', 'E22', 'F22', 'C23', 'D23', 'E23', 'F23'],
    'SPAIN': ['C25', 'D25', 'E25', 'F25', 'C26', 'D26', 'E26', 'F26', 'C27', 'D27', 'E27', 'F27', 'C28', 'D28', 'E28',
              'F28', 'C29', 'D29', 'E29', 'F29', 'C30', 'D30', 'E30', 'F30'],
    'RUSSIA': ['C32', 'D32', 'E32', 'F32', 'C33', 'D33', 'E33', 'F33', 'C34', 'D34', 'E34', 'F34', 'C35', 'D35', 'E35',
               'F35', 'C36', 'D36', 'E36', 'F36', 'C37', 'D37', 'E37', 'F37'],
    'CANADA': ['I11', 'J11', 'K11', 'L11', 'I12', 'J12', 'K12', 'L12', 'I13', 'J13', 'K13', 'L13', 'I14', 'J14', 'K14',
               'L14', 'I15', 'J15', 'K15', 'L15', 'I16', 'J16', 'K16', 'L16'],
    'NA': ['I4', 'J4', 'K4', 'L4', 'I5', 'J5', 'K5', 'L5', 'I6', 'J6', 'K6', 'L6', 'I7', 'J7', 'K7', 'L7', 'I8', 'J8',
           'K8', 'L8', 'I9', 'J9', 'K9', 'L9'],
    'GERMANY': ['I18', 'J18', 'K18', 'L18', 'I19', 'J19', 'K19', 'L19', 'I20', 'J20', 'K20', 'L20', 'I21', 'J21', 'K21',
                'L21', 'I22', 'J22', 'K22', 'L22', 'I23', 'J23', 'K23', 'L23'],
    'PORTUGAL': ['I25', 'J25', 'K25', 'L25', 'I26', 'J26', 'K26', 'L26', 'I27', 'J27', 'K27', 'L27', 'I28', 'J28',
                 'K28', 'L28', 'I29', 'J29', 'K29', 'L29', 'I30', 'J30', 'K30', 'L30'],
    'IRELAND': ['I32', 'J32', 'K32', 'L32', 'I33', 'J33', 'K33', 'L33', 'I34', 'J34', 'K34', 'L34', 'I35', 'J35', 'K35',
                'L35', 'I36', 'J36', 'K36', 'L36', 'I37', 'J37', 'K37', 'L37'],
    'ITALY': ['O18', 'P18', 'Q18', 'R18', 'O19', 'P19', 'Q19', 'R19', 'O20', 'P20', 'Q20', 'R20', 'O21', 'P21', 'Q21',
              'R21', 'O22', 'P22', 'Q22', 'R22', 'O23', 'P23', 'Q23', 'R23'],
    'IBERIA': ['O25', 'P25', 'Q25', 'R25', 'O26', 'P26', 'Q26', 'R26', 'O27', 'P27', 'Q27', 'R27', 'O28', 'P28', 'Q28',
               'R28', 'O29', 'P29', 'Q29', 'R29', 'O30', 'P30', 'Q30', 'R30'],
    'BELGIUM': ['O32', 'P32', 'Q32', 'R32', 'O33', 'P33', 'Q33', 'R33', 'O34', 'P34', 'Q34', 'R34', 'O35', 'P35', 'Q35',
                'R35', 'O36', 'P36', 'Q36', 'R36', 'O37', 'P37', 'Q37', 'R37'],
    'WE': ['O4', 'P4', 'Q4', 'R4', 'O5', 'P5', 'Q5', 'R5', 'O6', 'P6', 'Q6', 'R6', 'O7', 'P7', 'Q7', 'R7', 'O8', 'P8',
           'Q8', 'R8', 'O9', 'P9', 'Q9', 'R9'],
    'EMEA': ['O11', 'P11', 'Q11', 'R11', 'O12', 'P12', 'Q12', 'R12', 'O13', 'P13', 'Q13', 'R13', 'O14', 'P14', 'Q14',
             'R14', 'O15', 'P15', 'Q15', 'R15', 'O16', 'P16', 'Q16', 'R16']
}


def update_cells_with_data(sheet, df):
    """Update Excel sheet cells with data from the DataFrame based on the mapping."""
    manufacturers = ['ALL', 'LIFESCAN', 'ROCHE', 'ASCENSIA', 'ABBOTT', 'OTHER']
    fields = ['volume_in_millions', 'yoy_growth', 'mkt_share_present_yr', 'share_change_points']

    for country, cells in country_cells_mapping.items():
        for i, manufacturer in enumerate(manufacturers):
            for j, field in enumerate(fields):
                cell = cells[i * len(fields) + j]
                value = df[(df['country'] == country) & (df['manufacturer'] == manufacturer)] \
                    [field].iloc[0]
                sheet[cell].value = value


def update_date_cells(sheet, max_date):
    """Update specific cells in the Excel sheet with formatted date information."""
    formatted_date = max_date.strftime('%b') + f" YTD '{max_date.strftime('%y')} Strips, MM"
    sheet['C2'].value = formatted_date
    sheet['I2'].value = formatted_date
    sheet['O2'].value = formatted_date


def clear_unused_cells(sheet):
    """Clear values in specific unused cells in the Excel sheet."""
    unused_cells = ['E4', 'E11', 'E18', 'E25', 'E32', 'F4', 'F11', 'F18', 'F25', 'F32',
                    'K4', 'K11', 'K18', 'K25', 'K32', 'L4', 'L11', 'L18', 'L25', 'L32',
                    'Q4', 'Q11', 'Q18', 'Q25', 'Q32', 'R4', 'R11', 'R18', 'R25', 'R32']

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

        logger.info("{app_name}: Updating cells with data".format(app_name=app_name))
        update_cells_with_data(sheet, df)
        logger.info("{app_name}: Updating date cells".format(app_name=app_name))
        update_date_cells(sheet, df['date'].max())
        logger.info("{app_name}: Clearing unused cells".format(app_name=app_name))
        clear_unused_cells(sheet)

        """Generate the output file path based on the maximum date in the DataFrame."""
        max_date = df['date'].max()
        report_file_name = f"{max_date.strftime('%Y')} {max_date.strftime('%m')} YTD Volume Share Exec Cheat Sheet.xlsx"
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


