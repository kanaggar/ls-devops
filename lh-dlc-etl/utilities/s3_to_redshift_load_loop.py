import sys
import psycopg2
from awsglue.utils import getResolvedOptions
import datetime
import logging
import boto3
import utility_modules

args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'SSM_PARAMETER_NAME'])

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.info("TESTING check..!!")


def get_running_job_id(job_name):
    session = boto3.session.Session()
    glue_client = session.client('glue')
    try:
        response = glue_client.get_job_runs(JobName=job_name)
        for res in response['JobRuns']:
            print("Job Run id is:" + res.get("Id"))
            print("status is:" + res.get("JobRunState"))
            if res.get("JobRunState") == "SUCCEEDED":
                return res.get("Id")
        else:
            return None
    except ClientError as e:
        raise Exception("boto3 client error in get_status_of_job_all_runs: {}".format(e))
    except Exception as e:
        raise Exception("Unexpected error in get_status_of_job_all_runs: {}".format(e))


def call_proc(v_config_key):
    ###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
    output_data_count = 0
    v_key_val, v_raw_ingest_start_time, v_zone, app_name = "NA", "NA", "NA", "NA"
    v_error = ""
    v_layer_type = "REDSHIFT_COPY_CALL"
    redshift_update_items = {'id_key': v_config_key, 'glue_redshift_job_id': v_config_key, 'glue_redshift_job_id': 'NA',
                             'app_name': 'NA',
                             'wf_name': 'NA', 'redshift_schema': 'NA', 'target_table_name': 'NA',
                             'input_data_path': 'NA', 'ENV': 'NA'}

    ############################################################################################################################################

    try:

        v_env = args['ENV'].lower().strip()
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
            # raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))

        config_records = response['Items']
        if len(config_records) != 1:
            v_error = "scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(
                config_records)
            utility_modules.message_content(redshift_update_items, v_error, v_layer_type, v_env)
            raise ValueError(
                "scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(
                    config_records))

        config_record = config_records[0]
        app_name = config_record["app_name"]
        v_imrole = config_record["imrole"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID)
        v_delimiter = config_record["delimiter"]
        v_target_table_name = config_record["target_table_name"]
        v_redshift_schema = config_record["redshift_schema"]
        v_ignore_header = config_record["ignore_header"]
        v_csv_copy_option = config_record["csv_copy_option"]
        v_max_error = config_record["max_error"]
        v_wf_name = config_record['wf_name'].format(ENV=ENV)
        try:
            v_columns = config_record['columns']
        except Exception:
            v_columns = ""
        try:
            v_pre_query = config_record['pre_query']
        except Exception:
            v_pre_query = ""
        try:
            v_post_query = config_record['post_query']
        except Exception:
            v_post_query = ""

        try:
            v_dateformat = config_record['dateformat']
        except Exception:
            v_dateformat = 'auto'

        job_id = args['JOB_NAME']
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))

        job_run_id = get_running_job_id(job_id)
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))

        redshift_update_items['glue_redshift_job_id'] = job_id
        redshift_update_items['glue_redshift_job_run_id'] = job_run_id
        redshift_update_items['app_name'] = app_name
        redshift_update_items['wf_name'] = v_wf_name
        redshift_update_items['target_table_name'] = v_target_table_name
        redshift_update_items['redshift_schema'] = v_redshift_schema

        secret_name = config_record["secret_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                          AWS_REGION_NAME=AWS_REGION_NAME)
        region_name = config_record["secret_region_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                                 AWS_REGION_NAME=AWS_REGION_NAME)
        v_data_source = config_record["source"]
        v_ingestion_subject = config_record["ingestion_subject"]
        print(secret_name)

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
        # username, password, host, dbname, port=utility_modules.get_secret(secret_name)
        username, password = utility_modules.get_secret(secret_name)
        logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))

        logger.info("{app_name}: Starting SSM Fetch".format(app_name=app_name))

        v_ssm_parameter_name = args['SSM_PARAMETER_NAME']
        host, dbname, port = utility_modules.ssm_parameter_name(v_ssm_parameter_name)

        logger.info("{app_name}: Ending SSM Fetch".format(app_name=app_name))
        ######################################################################################################

        v_process = config_record["redshift_pickup_location"]
        v_key_val_pattern = "{}-{}-".format(v_data_source, v_ingestion_subject)
        logger.info("{app_name}: v_key_val_pattern=[{v_key_val_pattern}]".format(app_name=app_name,
                                                                                 v_key_val_pattern=v_key_val_pattern))

        response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)
        fetched_records_count=len(records)
        print(fetched_records_count)

        if fetched_records_count >= 1:
            print('Test Loop')
            for iterate in range(fetched_records_count):
                response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)
                latest_record = records[0]
            # for record in records:
            #     v_key_val = record["ID-Key"]
            #     v_raw_ingest_start_time = record["raw_ingest_start_time"]
            #     v_is_redshift_ingested = 'No'
            #     # keeping one record always empty
            #     if latest_record["raw_ingest_start_time"] != v_raw_ingest_start_time:
            #         update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
            #                             'is_redshift_ingested': v_is_redshift_ingested}
            #         print("Reached Here 1st part")
            #         logger.info("{app_name}: process log update dict:{update_info_dict}".format(app_name=app_name,
            #                                                                                     update_info_dict=update_info_dict))
            #         response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict,
            #                                                                                       v_starting_zone)
                records.clear()
                records.append(latest_record)
                records = records[0]
                v_key_val = records["ID-Key"]
                v_raw_ingest_start_time = records["raw_ingest_start_time"]
                v_process_folder_name = latest_record["process_folder_name"]
                v_process_folder_name = v_process_folder_name.replace("'", "''")
                print("Folder Name updated path:", v_process_folder_name)
                redshift_update_items['input_data_path'] = v_process_folder_name

                print("2: ", response_code)
                print("3: ", records)

                logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,
                                                                                                       response_code=response_code))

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
                #
                # conn = psycopg2.connect(
                #    host='lh-nonprod-redshift-us-east-1.cubdjtzyh3qw.us-east-1.redshift.amazonaws.com',
                #    port=5439,
                #    database='nonprod-dlc',
                #    user='etl_user',
                #    password='Etl1pass'
                #    )

                cur = conn.cursor()
                v_copy_command = f'''
                {v_pre_query};
                COPY {v_redshift_schema}.{v_target_table_name} {v_columns}
                FROM '{v_process_folder_name}' 
                iam_role '{v_imrole}'
                {v_csv_copy_option} IGNOREHEADER {v_ignore_header} MAXERROR {v_max_error} REGION '{AWS_REGION_NAME}' dateformat '{v_dateformat}' DELIMITER '{v_delimiter}' ;
                {v_post_query};
                commit;
                '''
                print('Copy Command: ', v_copy_command)
                logger.info("{app_name}: CALLING Copy Command {v_copy_command} in PG".format(app_name=app_name,
                                                                                             v_copy_command=v_copy_command))
                cur.execute(v_copy_command)
                commit = 'commit'
                print('commit:', commit)
                logger.info('commit:', commit)
                cur.execute(commit)
                logger.info("{app_name}: Execution of Copy Command {v_copy_command} is Done in PG".format(app_name=app_name,
                                                                                                          v_copy_command=v_copy_command))
                conn.commit()
                logger.info("{app_name}: Connection Commit is done in PG".format(app_name=app_name))
                cur.close()
                conn.close()
                logger.info("{app_name}: Closing the cursor, Finishing the pyshell Job".format(app_name=app_name))
                v_output_path = v_target_table_name
                output_data_count = -1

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

                current_ts = datetime.datetime.now()
                current_ts_formatted2 = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
                v_redshift_start_time = current_ts_formatted2

                update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                                    'redshift_target_table': v_target_table_name, 'redshift_error': v_error_short,
                                    'redshift_start_time': v_redshift_start_time, 'glue_redshift_job_id': job_id,
                                    'glue_redshift_job_run_id': job_run_id}
                print(update_info_dict)
                response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
                logger.info(
                    "{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(
                        app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))



    except Exception as e:
        v_error = str(e)
        v_output_path = ""
        output_data_count = 0
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name, v_error=v_error))
        # print("process_log_updation: ERROR Captured during actual data Update:{}".format(e))
        # raise e

    if v_error != "":
        utility_modules.message_content(redshift_update_items, v_error, v_layer_type, v_env)
        raise RuntimeError(
            "{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,
                                                                                                   v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,
                                                                                        v_config_key=v_config_key))

