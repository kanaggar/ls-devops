import sys
import psycopg2
from awsglue.utils import getResolvedOptions
import datetime
import logging
import boto3
import utility_modules
from tempfile import NamedTemporaryFile

args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','SSM_PARAMETER_NAME'])

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

#define S3 resource
s3_resource = boto3.resource('s3')

#define S3 client
s3_client = boto3.client('s3')


def call_proc(v_config_key):
    ###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
    v_key_val, v_raw_ingest_start_time, v_zone, app_name = "NA", "NA", "NA", "NA"
    job_id = args['JOB_NAME']
    v_env = args['ENV'].lower().strip()
    v_error = ""
    v_layer_type = "REDSHIFT_UNLOAD_CALL"
    redshift_update_items = {'id_key': v_config_key, 'glue_redshift_job_id': job_id, 'app_name': 'NA', 'wf_name': 'NA', 'redshift_schema': 'NA', 'input_data_path': 'NA', 'ENV': 'NA'}
    output_data_count=0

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
        v_no_header = config_record['without_header']

        sftp_target_location = config_record['sftp_target_location']

        v_outbound_bucket_name = config_record['outbound_bucket_name'].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        v_outbound_path = config_record['outbound_path']

        outbound_file_name = config_record["outbound_file_name"].format(FISCAL_YEAR=v_year)
        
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
        
        
        job_run_id=utility_modules.get_glue_job_run_id(job_id)
        params_dict = {'data_source': v_data_source, 'ingestion_subject': v_ingestion_subject.lower(), 'job_id': job_id, 'job_run_id': job_run_id}
        metadata_initial_insert_dict_formed, v_key_val, v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(params_dict)

        logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(app_name=app_name, metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))

        response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)

        logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name, response_code=response_code))

        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
        

        
        #Initialize FTP client
        ftp_client = utility_modules.get_ftp_server_conn(v_env)
        logger.info("{app_name}: Initialize FTP client completed - {ftp_client}".format(app_name=app_name,ftp_client=ftp_client))
        
        with NamedTemporaryFile() as tmp:
            temporary_filename = '/tmp/{}'.format(outbound_file_name)
            s3_client.download_file(v_outbound_bucket_name, v_outbound_path+'/'+outbound_file_name+'000', temporary_filename)
        logger.info("{app_name}: File downloaded to temporary location".format(app_name=app_name))
        
        if v_no_header.upper() == 'Y':
            with NamedTemporaryFile(mode='w+b', delete=False) as tmp_no_header:
                temporary_filename_no_header = tmp_no_header.name
                with open(temporary_filename, 'rb') as original_file:
            # Skip the first line (header)
                    next(original_file)
            # Write the rest of the content to the new file
                    tmp_no_header.write(original_file.read())
            
            with open(temporary_filename_no_header, 'rb') as f:
                ftp_client.storbinary(f'STOR {sftp_target_location}/{outbound_file_name}', f)
            logger.info("{app_name}: File uploaded without header to Citrix location".format(app_name=app_name))
        
        else:
            with open(temporary_filename, 'rb') as f:
                ftp_client.storbinary(f'STOR {sftp_target_location}/{outbound_file_name}', f)
            logger.info("{app_name}: File uploaded to Citrix location".format(app_name=app_name))
        


        ############################################### POST-PROCESS LOGGING ACTIVITY STARTS #######################################################
        if len(v_error) > 500:
            output_data_count=0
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
        
        v_raw_ingest_start_time = current_ts_formatted2
        
        v_raw_folder_name=outbound_file_name
        update_info_dict={'ID-Key':v_key_val,'raw_ingest_start_time':v_raw_ingest_start_time,'raw_folder_Name': v_raw_folder_name,'raw_ingest_errors':v_error_short,'raw_data_count':output_data_count}
        print(update_info_dict)
        response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict,v_end_zone)
        logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name,response_code=response_code,attribute_changed_value=attribute_changed_value))

    except Exception as e:
        v_error = str(e)
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name,v_error=v_error))

    if v_error != "":
        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name, v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))

        
