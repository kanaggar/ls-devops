import sys
import psycopg2
from awsglue.utils import getResolvedOptions
import datetime
import logging
import boto3
import s3_to_redshift_njt_load
import utility_modules
import os

args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'SSM_PARAMETER_NAME'])
s3_client = boto3.client('s3')
logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


def call_proc(v_config_key):

    ###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
    v_key_val, v_raw_ingest_start_time, v_zone, app_name = "NA", "NA", "NA", "NA"
    job_id = args['JOB_NAME']
    v_env = args['ENV'].lower().strip()
    v_error = ""
    v_layer_type = "REDSHIFT_COPY_CALL"
    redshift_update_items = {'id_key': v_config_key, 'glue_redshift_job_id': job_id, 'app_name': 'NA', 'wf_name': 'NA',
                             'redshift_schema': 'NA', 'input_data_path': 'NA', 'ENV': 'NA'}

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
            v_error = "scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(
                config_records)
            raise ValueError(v_error)

        config_record = config_records[0]
        app_name = config_record["app_name"]
        v_imrole = config_record["imrole"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID)
        v_delimiter = config_record["delimiter"]
        v_target_table_name=config_record["target_table"]
        v_target_table_name_w = config_record["target_table_name_w"]
        v_target_table_name_s = config_record["target_table_name_s"]
        v_col_name=config_record["col_name"]
        v_data_invalid_s3_path=config_record["data_invalid_s3_path"]
        v_s3_bucket_name=config_record["s3_bucket_name"].format(ENV=ENV,AWS_REGION_NAME=AWS_REGION_NAME,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID )
        v_parameter_string=config_record["parameter_string"]
        v_sender_email=config_record["sender_email"]
        v_recipient_email=config_record["recipient_email"]
        v_subject=config_record["subject"].format(ENV=ENV)
        v_subject_njt = config_record["subject_njt"].format(ENV=ENV)
        v_body_text=config_record["body_text"].format(job_id=job_id,current_ts_formatted2=current_ts_formatted2)
        v_body_text_njt = config_record["body_text_njt"].format(job_id=job_id, current_ts_formatted2=current_ts_formatted2)
        v_redshift_schema = config_record["redshift_schema"]
        v_ignore_header = config_record["ignore_header"]
        v_csv_copy_option = config_record["csv_copy_option"]
        v_max_error = config_record["max_error"]
        v_wf_name = config_record['wf_name'].format(ENV=ENV)

        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))

        job_run_id = utility_modules.get_glue_job_run_id(job_id)
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))

        redshift_update_items['glue_redshift_job_id'] = job_id
        redshift_update_items['glue_redshift_job_run_id'] = job_run_id
        redshift_update_items['app_name'] = app_name
        redshift_update_items['wf_name'] = v_wf_name
        redshift_update_items['redshift_schema'] = v_redshift_schema

        secret_name = config_record["secret_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                          AWS_REGION_NAME=AWS_REGION_NAME)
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

        v_process = config_record["redshift_pickup_location"]
        v_key_val_pattern = "{}-{}-".format(v_data_source, v_ingestion_subject)
        logger.info("{app_name}: v_key_val_pattern=[{v_key_val_pattern}]".format(app_name=app_name,
                                                                                 v_key_val_pattern=v_key_val_pattern))

        response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)

        if len(records) >= 1:
            latest_record = max(records, key=lambda x: x['raw_ingest_start_time'])
            v_key_val = latest_record["ID-Key"]
            v_raw_ingest_start_time = latest_record["raw_ingest_start_time"]
            v_process_folder_name = latest_record["process_folder_name"]
            redshift_update_items['input_data_path'] = v_process_folder_name

            logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,
                                                                                                   response_code=response_code))

        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
            v_error = ""
            conn = psycopg2.connect(
                host=host,
                port=port,
                database=dbname,
                user=username,
                password=password
            )

            cur1 = conn.cursor()
            v_copy_command = f'''
                        Truncate table {v_redshift_schema}.{v_target_table_name_w};
                        COPY {v_redshift_schema}.{v_target_table_name_w}
                        FROM '{v_process_folder_name}' 
                        iam_role '{v_imrole}'
                        {v_csv_copy_option} IGNOREHEADER {v_ignore_header} MAXERROR {v_max_error} REGION '{AWS_REGION_NAME}' dateformat 'auto' DELIMITER '{v_delimiter}' ;
                        commit;
                        '''

            logger.info("{app_name}: CALLING Copy Command {v_copy_command} in PG".format(app_name=app_name, v_copy_command=v_copy_command))
            cur1.execute(v_copy_command)
            commit = 'commit'
            logger.info('commit:', commit)
            cur1.execute(commit)
            logger.info("{app_name}: Execution of Copy Command {v_copy_command} is Done in PG".format(app_name=app_name, v_copy_command=v_copy_command))
            cur1.close()

            cur2 = conn.cursor()

            diff_check_query =config_record['diff_check_query']

            cur2.execute(diff_check_query)
            result = cur2.fetchone()
            number_of_rows = result[0]
            print(number_of_rows)
            v_recipient_email = v_recipient_email.strip("[]").split(",")
            if number_of_rows > 0:
                cur3 = conn.cursor()
                v_copy_command = f'''
                                        Truncate table {v_redshift_schema}.{v_target_table_name_w};
                                        Truncate table {v_redshift_schema}.{v_target_table_name_s};
                                        COPY {v_redshift_schema}.{v_target_table_name_s}
                                        FROM '{v_process_folder_name}' 
                                        iam_role '{v_imrole}'
                                        {v_csv_copy_option} IGNOREHEADER {v_ignore_header} MAXERROR {v_max_error} REGION '{AWS_REGION_NAME}' dateformat 'auto' DELIMITER '{v_delimiter}' ;
                                        commit;
                                        '''

                logger.info("{app_name}: CALLING Copy Command {v_copy_command} in PG".format(app_name=app_name, v_copy_command=v_copy_command))
                cur3.execute(v_copy_command)
                commit = 'commit'
                logger.info('commit:', commit)
                cur3.execute(commit)
                logger.info("{app_name}: Execution of Copy Command {v_copy_command} is Done in PG".format(app_name=app_name, v_copy_command=v_copy_command))
                cur3.close()

                cur4 = conn.cursor()

                sell_out_nijitenkun_data_query =config_record['sell_out_nijitenkun_data_query']

                cur4.execute(sell_out_nijitenkun_data_query)
                result = cur4.fetchall()
                column_names = [desc[0] for desc in cur4.description]
                print(column_names)
                data_valid = []
                data_invalid = []

                for row in result:
                    if row[8] is None or row[9] is None or row[10] is None:
                        data_invalid.append(row)
                    else:
                        data_valid.append(row[:8])
                data_invalid_count=len(data_invalid)
                insert_query = f"""INSERT INTO {v_redshift_schema}.{v_target_table_name} {v_col_name} VALUES {v_parameter_string}"""
                print(insert_query)
                for row in data_valid:
                    formatted_row = [f"'{item}'" for item in row]  # Add quotes to each item
                    formatted_query = insert_query % tuple(formatted_row)
                    print(formatted_query)
                    cur4.execute(formatted_query)
                logger.info("{app_name}: Data inserted into the target_table {v_target_table_name}  in PG".format(app_name=app_name,v_target_table_name=v_target_table_name))

                if data_invalid_count>0:
                    utility_modules.create_and_upload_csv_with_header(data_invalid,column_names,v_data_invalid_s3_path,v_s3_bucket_name)
                    logger.info("{app_name}: File uploaded to the s3 bucket {v_s3_bucket_name}".format(
                        app_name=app_name, v_s3_bucket_name=v_s3_bucket_name))
                    attachment_path = utility_modules.download_from_s3(v_s3_bucket_name, v_data_invalid_s3_path)
                    if not os.path.isfile(attachment_path):
                        print(f"Error: Attachment file not found: {attachment_path}")
                    else:
                        utility_modules.send_email_with_attachment(v_sender_email, v_recipient_email, v_subject, v_body_text, attachment_path,AWS_REGION_NAME)
                    logger.info("{app_name}: Mail sent Successfully".format(
                        app_name=app_name))
                    try:
                        os.remove(attachment_path)
                        s3_client.delete_object(Bucket=v_s3_bucket_name, Key=v_data_invalid_s3_path)
                    except Exception as e:
                        print("File not found either at temp path or s3 location")
                else:
                    logger.info("{app_name}: Invalid Data not found".format(app_name=app_name))
                cur3.close()
                cur4.close()
            else:
                utility_modules.send_mail_with_ses(v_sender_email, v_recipient_email, v_subject_njt, v_body_text_njt,AWS_REGION_NAME)
                logger.info("{app_name}: Mail sent Successfully".format(
                    app_name=app_name))
            cur2.close()



            conn.commit()
            logger.info("{app_name}: Connection Commit is done in PG".format(app_name=app_name))


            conn.close()
            logger.info("{app_name}: Closing the cursor, Finishing the pyshell Job".format(app_name=app_name))


            ############################################### POST-PROCESS LOGGING ACTIVITY STARTS #######################################################
            if len(v_error) > 500:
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

            v_redshift_start_time = current_ts_formatted2

            update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                                'redshift_error': v_error_short, 'redshift_start_time': v_redshift_start_time,
                                'glue_redshift_job_id': job_id, 'glue_redshift_job_run_id': job_run_id}
            print(update_info_dict)
            response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
            logger.info(
                "{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(
                    app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))

    except Exception as e:
        v_error = str(e)
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name, v_error=v_error))

    if v_error != "":
        utility_modules.message_content(redshift_update_items, v_error, v_layer_type, v_env)
        raise RuntimeError(
            "{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,
                                                                                                   v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,
                                                                                        v_config_key=v_config_key))

