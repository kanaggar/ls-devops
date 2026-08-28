import sys
import psycopg2
from awsglue.utils import getResolvedOptions
import datetime
import logging
import utility_modules

args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','SSM_PARAMETER_NAME'])

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


def calculate_fiscal_year(outbound_file_name):
    if outbound_file_name.__contains__('(') and outbound_file_name.__contains__(')'):
        start_index = outbound_file_name.find("(") + 1
        end_index = outbound_file_name.find(")")
        substring = outbound_file_name[start_index:end_index]
        substring_r = outbound_file_name[start_index - 1:end_index + 1]
        operands = substring.split('-')
        fiscal_year = int(operands[0]) - int(operands[1])
        outbound_file_name = outbound_file_name.replace(substring_r, str(fiscal_year))
    return outbound_file_name


def call_proc(v_config_key):
    ###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
    v_key_val, v_raw_ingest_start_time, v_zone, app_name = "NA", "NA", "NA", "NA"
    job_id = args['JOB_NAME']
    v_env = args['ENV'].lower().strip()
    v_error = ""
    v_layer_type = "REDSHIFT_UNLOAD_CALL"
    redshift_update_items = {'id_key': v_config_key, 'glue_redshift_job_id': job_id, 'app_name': 'NA', 'wf_name': 'NA', 'redshift_schema': 'NA', 'input_data_path': 'NA', 'ENV': 'NA'}

    ############################################################################################################################################
    
    try:
        print("v_env=", v_env)
        AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)
        redshift_update_items['ENV'] = ENV

        ######################################################################################################
        current_ts = datetime.datetime.now()
        v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day
        current_ts_formatted2 = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        ######################################################################################################
        
        response = utility_modules.scan_dynamo_config_by_key(v_config_key)
        response_code = response['ResponseMetadata']['HTTPStatusCode']
        if response_code != 200:
            v_error = 'scan_dynamo_config_by_key fetch has failed for v_config_key={}'.format(v_config_key)

        config_records = response['Items']
        if len(config_records) != 1:
            v_error = "scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records)
            raise ValueError(v_error)

        config_record = config_records[0]
        app_name = config_record["app_name"]
        v_imrole = config_record["imrole"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID)
        v_delimiter = config_record["delimiter"]
        v_file_type = config_record.get("unload_file_type", " ")
        v_redshift_schema = config_record["redshift_schema"]
        v_wf_name = config_record['wf_name'].format(ENV=ENV)

        v_outbound_bucket_name = config_record['outbound_bucket_name'].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        v_outbound_path = config_record['outbound_path']

        outbound_file_name = config_record["outbound_file_name"].format(FISCAL_YEAR=v_year)
        outbound_file_name = calculate_fiscal_year(outbound_file_name)

        v_query = config_record['query']

        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
        
        job_run_id = utility_modules.get_glue_job_run_id(job_id)
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))

        redshift_update_items['glue_redshift_job_id'] = job_id
        redshift_update_items['glue_redshift_job_run_id'] = job_run_id
        redshift_update_items['app_name'] = app_name
        redshift_update_items['wf_name'] = v_wf_name
        redshift_update_items['redshift_schema'] = v_redshift_schema
        
        secret_name = config_record["secret_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        region_name = config_record["secret_region_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        v_data_source = config_record["source"]
        v_ingestion_subject = config_record["ingestion_subject"]

        v_zone = config_record["processing_zone"]

        v_starting_zone = v_zone
        if v_starting_zone.lower() == 'rds_start':
            v_end_zone = 'rds_end'
        elif v_starting_zone.lower() == 'process_start':
            v_end_zone = 'process_end'
        elif v_starting_zone.lower() == 'redshift_start':
            v_end_zone = 'redshift_end'
        else:
            v_end_zone = v_zone
 
        logger.info("{app_name}: Starting the pyshell Job in Glue".format(app_name=app_name))
        
        logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))

        username, password = utility_modules.get_secret(secret_name)
        logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))
        
        logger.info("{app_name}: Starting SSM Fetch".format(app_name=app_name))

        v_ssm_parameter_name = args['SSM_PARAMETER_NAME']
        host, dbname, port = utility_modules.ssm_parameter_name(v_ssm_parameter_name)
        
        logger.info("{app_name}: Ending SSM Fetch".format(app_name=app_name))
        ######################################################################################################

        v_key_val = "{}-{}-{}".format(v_data_source, v_ingestion_subject.lower(), current_ts_formatted2)
        logger.info("{app_name}: v_key_val=[{v_key_val}]".format(app_name=app_name, v_key_val=v_key_val))

        params_dict = {'data_source': v_data_source, 'ingestion_subject': v_ingestion_subject.lower(), 'job_id': job_id, 'job_run_id': job_run_id}
        metadata_initial_insert_dict_formed, v_key_val, v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(params_dict)

        logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(app_name=app_name, metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))

        response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)

        logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name, response_code=response_code))

        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
        v_error = ""
        conn = psycopg2.connect(
            host=host,
            port=port,
            database=dbname,
            user=username,
            password=password
            )

        cur = conn.cursor()

        fiscal_year = v_year

        v_unload_command = f'''
        unload ('{v_query}')
        to 's3://{v_outbound_bucket_name}/{v_outbound_path}/{outbound_file_name}'
        iam_role '{v_imrole}'
        delimiter '{v_delimiter}'
        {v_file_type}
        header
        parallel off
        allowoverwrite
        '''

        logger.info("{app_name}: CALLING Unload Command {v_unload_command} in PG".format(app_name=app_name, v_unload_command=v_unload_command))
        cur.execute("SET enable_case_sensitive_identifier TO true")
        cur.execute(v_unload_command)
        logger.info("{app_name}: Execution of Unload Command {v_unload_command} is Done in PG".format(app_name=app_name, v_unload_command=v_unload_command))
        cur.close()
        conn.close()
        logger.info("{app_name}: Closing the cursor, Finishing the pyshell Job".format(app_name=app_name))
        ############################################### POST-PROCESS LOGGING ACTIVITY STARTS #######################################################
        if len(v_error) > 500:
            try:
                v_error_short = v_error.split("Caused by:")[1].split("at ")[0]
            except Exception as e1:
                logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name,e=e1))
                try:
                    v_error_short = v_error.split("Trace:")[1].split("Exception:")[1]
                except Exception as e2:
                    logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name,e=e1))
                    v_error_short = v_error[:500]
        else:
            v_error_short = v_error
        
        v_redshift_start_time = current_ts_formatted2
        
        update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time, 'redshift_error': v_error_short, 'redshift_start_time': v_redshift_start_time, 'glue_redshift_job_id': job_id, 'glue_redshift_job_run_id': job_run_id}
        print(update_info_dict)
        response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict,v_end_zone)
        logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name,response_code=response_code,attribute_changed_value=attribute_changed_value))

    except Exception as e:
        v_error = str(e)
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name,v_error=v_error))

    if v_error != "":
        utility_modules.message_content(redshift_update_items, v_error, v_layer_type, v_env)
        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name, v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))

        
