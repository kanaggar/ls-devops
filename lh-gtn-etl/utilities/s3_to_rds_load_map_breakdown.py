import sys
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.sql import SparkSession
from pyspark.sql.functions import expr, input_file_name, col, regexp_extract
import datetime
import utility_modules
import pandas as pd

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME'])


def rds_load(v_config_key):
    ###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
    output_data_count = 0
    fetched_records_count = 0
    v_key_val, v_raw_ingest_start_time, v_zone, app_name = "NA", "NA", "NA", "NA"
    v_error,v_error_short = "",""
    v_layer_type = "RDS_LOAD"
    rds_update_items = {'id_key': v_config_key, 'glue_rds_job_id': v_config_key, 'glue_rds_job_run_id': 'NA', 'app_name': 'NA',
                        'glue_wf_name': 'NA', 'input_data_path': 'NA', 'rds_schema': 'NA', 'target_table_name': 'NA'}

    ############################################################################################################################################
    spark = SparkSession.builder.appName(app_name).getOrCreate()
    glueContext = GlueContext(spark)
    logger = glueContext.get_logger()

    try:
        v_env=args['ENV'].lower().strip()
        print("v_env=",v_env)
        AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV,APP = utility_modules.get_aws_paramteres(v_env)

        response = utility_modules.scan_dynamo_config_by_key(v_config_key)
        response_code = response['ResponseMetadata']['HTTPStatusCode']
        if response_code != 200:
            raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))

        config_records = response['Items']
        if len(config_records) != 1:
            raise ValueError(
                "scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(
                    config_records))

        config_record = config_records[0]
        app_name = config_record["app_name"]

        v_rds_schema = config_record["rds_schema"]
        v_target_table_name = config_record["target_table_name"]

        try:
            v_glue_wf_name = config_record['glue_wf_name'].format(APP=APP)
        except Exception:
            v_glue_wf_name = "NA"

        job_id = args['JOB_NAME']
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
        job_run_id = args['JOB_RUN_ID']
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))

        rds_update_items['glue_rds_job_id'] = job_id
        rds_update_items['glue_rds_job_run_id'] = job_run_id
        rds_update_items['app_name'] = app_name
        rds_update_items['glue_wf_name'] = v_glue_wf_name
        rds_update_items['rds_schema'] = v_rds_schema
        rds_update_items['target_table_name'] = v_target_table_name

        secret_name = config_record["secret_name"].format(APP=APP, ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        region_name = config_record["secret_region_name"].format(APP=APP, ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        v_data_source = config_record["source"]
        v_ingestion_subject = config_record["ingestion_subject"]
        v_zone = config_record["processing_zone"]
        v_starting_zone = v_zone
        if v_starting_zone.lower() == 'rds_start':
            v_end_zone = 'rds_end'
        elif v_starting_zone.lower() == 'process_start':
            v_end_zone = 'process_end'
        else:
            v_end_zone = v_zone

        v_base_s3_output_path = config_record["base_s3_output_path"].format(APP=APP, ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        v_special_datatype_casting_dict = config_record["special_datatype_casting_dict"]
        v_extra_column_addition_dict = config_record["extra_column_addition_dict"]
        v_query = config_record["query"]
        v_csv_schema = config_record["csv_schema"]
        v_rds_schema = config_record["rds_schema"]
        v_incremental_fetch_expr = config_record["incremental_fetch_expr"]
        v_special_data_filter_expr = config_record["special_data_filter_expr"]
        v_target_table_name = config_record["target_table_name"]
        v_mapping_table_name = config_record["mapping_table_name"]
        v_process = config_record["RDS_pickup_location"]

        if config_record["spark_write_mode"] == "":
            v_spark_write_mode = "append"
        else:
            v_spark_write_mode = config_record["spark_write_mode"]

        if config_record["files_output_count"] == "":
            v_files_output_count = 1
        else:
            v_files_output_count = int(config_record["files_output_count"])

        current_ts = datetime.datetime.now()
        logger.info("{app_name}: current timestamp: {current_ts}".format(app_name=app_name, current_ts=current_ts))

        spark = SparkSession.builder.appName(app_name).getOrCreate()
        glueContext = GlueContext(spark)
        logger = glueContext.get_logger()
        job = Job(glueContext)
        job.init(args['JOB_NAME'], args)
        logger.info("{app_name}: Master Job starting..for config-Key: {v_config_key} ".format(app_name=app_name, v_config_key=v_config_key))
        logger.info("{app_name}: v_args:{v_args}".format(app_name=app_name, v_args=args))

        try:
            if v_special_datatype_casting_dict == "":
                v_special_datatype_casting_dict = {}
        except Exception:
            v_special_datatype_casting_dict = {}

        try:
            if v_extra_column_addition_dict == "":
                v_extra_column_addition_dict = {}
        except Exception:
            v_extra_column_addition_dict = {}
        ############################################### PRE-PROCESS LOGGING ACTIVITY STARTS #######################################################

        job_id = args['JOB_NAME']
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
        job_run_id = args['JOB_RUN_ID']
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))

        ######################################################################################################
        current_ts = datetime.datetime.now()
        current_ts_formatted2 = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        v_rds_start_time = current_ts_formatted2
        ######################################################################################################
    
        v_key_val_pattern = "{}-{}-".format(v_data_source, v_ingestion_subject)
        logger.info("{app_name}: v_key_val_pattern=[{v_key_val_pattern}]".format(app_name=app_name, v_key_val_pattern=v_key_val_pattern))

        response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)
        logger.info("{app_name}: scan_process_log response_code: {response_code} ".format(app_name=app_name,
                                                                                          response_code=response_code))
        fetched_records_count = len(records)
        logger.info("{app_name}: Fetched metadata process-records(fetched_records_count={fetched_records_count}): {records} ".format(
                app_name=app_name, fetched_records_count=fetched_records_count, records=records))

        ###########################################################################################################

        if fetched_records_count == 0:
            logger.warn("{app_name}: Since no process log records have got fetched, Master Job EXITING..for config-Key:{v_config_key}!!".format(app_name=app_name, v_config_key=v_config_key))
        else:
            folders_dict_to_process = {}
            raw_file_src_create_ts_dict = {}

            for i in range(0, fetched_records_count):
                record = records[i]
                v_src_create_date_citrix = str(record["src_create_date"]).strip()
                logger.info("{app_name}: v_src_create_date_citrix={v_src_create_date_citrix}".format(app_name=app_name, v_src_create_date_citrix=v_src_create_date_citrix))
                v_raw_file_name = record["raw_file_name"].strip()
                logger.info("{app_name}: v_raw_file_name={v_raw_file_name}".format(app_name=app_name, v_raw_file_name=v_raw_file_name))
                raw_file_src_create_ts_dict[v_raw_file_name] = v_src_create_date_citrix

                if v_process.lower() in ['raw2rds', 'raw2process']:
                    v_raw_folder_name = record["raw_folder_Name"]
                    print(v_raw_folder_name)
                    if not v_raw_folder_name.startswith('s3://'):
                        v_raw_folder_name = 's3://' + v_raw_folder_name
                    print(v_raw_folder_name)
                    try:
                        folders_dict_to_process[v_raw_folder_name] += 1
                    except Exception:
                        folders_dict_to_process[v_raw_folder_name] = 1
                elif v_process.lower() in ['process2rds']:
                    v_process_folder_name = record["process_folder_name"]
                    print(v_process_folder_name)
                    if not v_process_folder_name.startswith('s3://'):
                        v_process_folder_name = 's3://' + v_process_folder_name
                    print(v_process_folder_name)
                    try:
                        folders_dict_to_process[v_process_folder_name] += 1
                    except Exception:
                        folders_dict_to_process[v_process_folder_name] = 1


            folders_dict_to_process_list=list(folders_dict_to_process.keys())
            logger.info("{app_name}: folders_dict_to_process_list={folders_dict_to_process_list}".format(app_name=app_name, folders_dict_to_process_list=folders_dict_to_process_list))
            df_read_s3_cnt = 0
            
            if len(folders_dict_to_process_list)==0:
                logger.info("{app_name}: folders_dict_to_process_list is EMPTY,hence Process will exit from here without any further processing".format(app_name=app_name))
            else:
            
                v_distinct_paths_to_read = folders_dict_to_process_list
                rds_update_items['input_data_path'] = v_distinct_paths_to_read
                
                logger.info("{app_name}: v_distinct_paths_to_read={v_distinct_paths_to_read}".format(app_name=app_name, v_distinct_paths_to_read=v_distinct_paths_to_read))
                logger.info("{app_name}: raw_file_src_create_ts_dict={raw_file_src_create_ts_dict}".format(app_name=app_name, raw_file_src_create_ts_dict=raw_file_src_create_ts_dict))
                
                # Convert the Python dictionary to a list of tuples
                raw_file_src_create_ts_data = [(key, value) for key, value in raw_file_src_create_ts_dict.items()]
                # Convert the list of tuples to a Pandas DataFrame
                raw_file_src_create_ts_pandas_df = pd.DataFrame(raw_file_src_create_ts_data, columns=['raw_file_name', 'citrix_file_created_ts'])
                # Convert the Pandas DataFrame to a Spark DataFrame
                raw_file_src_create_ts_pandas_spark_df = spark.createDataFrame(raw_file_src_create_ts_pandas_df)
                ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
                v_error = ""
                ######################################################################################################
                
                logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))
                username, password, url, driver_class = utility_modules.get_secret(secret_name, region_name)
                logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))
                
                ######################################################################################################
                logger.info("{app_name}: Source data would be Fetched using s3 scan from : {v_distinct_paths_to_read}".format(app_name=app_name, v_distinct_paths_to_read=v_distinct_paths_to_read))
                
                logger.info("{app_name}: Starting S3 data Fetch".format(app_name=app_name))
                
                df_read_s3 = spark.read.option("header", True).option("inferSchema", True)\
                                       .csv(v_distinct_paths_to_read)\
                                       .dropDuplicates()\
                                       .withColumn("input_file_name", input_file_name())
                
                # rename column names
                if v_rds_schema != "":
                    v_new_column_name_list = v_rds_schema.split(",")
                    v_new_column_name_list.append("input_file_name")
                    df_read_s3 = df_read_s3.toDF(*v_new_column_name_list)
                
                # add extra column and value
                if v_extra_column_addition_dict != {}:
                    df_read_s3 = df_read_s3.withColumn(v_extra_column_addition_dict['column_name'], expr(""" {} """.format(v_extra_column_addition_dict['column_expression'])))
                
                logger.info("{app_name}: Starting master table read from RDS: {v_mapping_table_name} ".format(app_name=app_name, v_mapping_table_name=v_mapping_table_name))
                df_dim_table_read = spark.read \
                    .format("jdbc") \
                    .option("url", url) \
                    .option("driver", driver_class) \
                    .option("dbtable", v_mapping_table_name) \
                    .option("user", username) \
                    .option("password", password) \
                    .load()
                
                # join master table to drive product and proxy_product
                df_s3_temp = df_read_s3.alias("df_s3_temp")
                df_db_temp = df_dim_table_read.alias("df_db_temp")
                
                df_read_s3 = df_s3_temp.join(df_db_temp, col("product_description") == col("product_desc"), 'left') \
                    .select("df_s3_temp.*", col("product_type").alias("product"), col("proxy_product"))
                
                ##Deriving the only file_name
                df_read_s3 = df_read_s3.withColumn("input_file_name_mod", expr(""" regexp_extract( input_file_name, '([^/]+)$',1) """))
                
                df_read_s3 = df_read_s3.join(raw_file_src_create_ts_pandas_spark_df, [df_read_s3.input_file_name_mod == raw_file_src_create_ts_pandas_spark_df.raw_file_name], 'left_outer') \
                    .withColumn("citrix_file_created_ts_derived", expr(""" cast(citrix_file_created_ts as timestamp) """)) \
                    .drop(*["raw_file_name", "input_file_name_mod", "citrix_file_created_ts"])
                
                df_read_s3 = df_read_s3.withColumn("gtn_created_ts", expr(""" case when citrix_file_created_ts_derived is not null then citrix_file_created_ts_derived else current_timestamp() end """)) \
                    .filter(expr(""" {} """.format(v_special_data_filter_expr))) \
                    .drop(*["citrix_file_created_ts_derived"])
                
                logger.info("{app_name}: data schema:{v_schema}".format(app_name=app_name, v_schema=df_read_s3.schema))
                
                df_read_s3_cnt = df_read_s3.count()
                logger.info("{app_name}: df_read_s3_cnt={df_read_s3_cnt}".format(app_name=app_name, df_read_s3_cnt=df_read_s3_cnt))
                logger.info("{app_name}: Ending Source data Read Df preparation".format(app_name=app_name))
                
                if v_special_datatype_casting_dict != {}:
                    logger.info("{app_name}: Starting Special dataType casting as per the input Configuration: v_special_datatype_casting_dict={v_special_datatype_casting_dict}".format(
                            app_name=app_name, v_special_datatype_casting_dict=v_special_datatype_casting_dict))
                    for e in v_special_datatype_casting_dict.keys():
                        v_casted_expr = "cast(`" + e + "` as " + v_special_datatype_casting_dict[e] + ")"
                        df_read_s3 = df_read_s3.withColumn("{}".format(e), expr(""" {} """.format(v_casted_expr)))
                
                logger.info("{app_name}: Post Casting, df_read_s3_schema:{df_read_s3_schema}".format(app_name=app_name, df_read_s3_schema=df_read_s3.schema))
                
                logger.info("{app_name}: Starting data write onto RDS: {v_target_table_name} ".format(app_name=app_name, v_target_table_name=v_target_table_name))
                df_read_s3.write \
                    .format("jdbc") \
                    .mode(v_spark_write_mode) \
                    .option("url", url) \
                    .option("driver", driver_class) \
                    .option("dbtable", v_target_table_name) \
                    .option("user", username) \
                    .option("password", password) \
                    .save()
                
                logger.info("{app_name}: Ending RDS write at: {v_target_table_name}".format(app_name=app_name, v_target_table_name=v_target_table_name))

        logger.info("{app_name}: SUCCESS Scenario,Post RDS write,Updating Dynamo Log is started".format(app_name=app_name))
        for i in range(0, fetched_records_count):
            record = records[i]
            v_key_val = record["ID-Key"]
            v_raw_ingest_start_time = record["raw_ingest_start_time"]
            
            update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                                'rds_target_table': v_target_table_name, 'rds_error': v_error_short,
                                'rds_data_count': df_read_s3_cnt, 'rds_start_time': v_rds_start_time,
                                'glue_rds_job_id': job_id, 'glue_rds_job_run_id': job_run_id}
            response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
            logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))
        logger.info("{app_name}: SUCCESS Scenario,Post RDS write,Updating Dynamo Log is finished".format(app_name=app_name))
        
    except Exception as e:
        v_error = str(e)
        v_output_path = ""
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name, v_error=v_error))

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

        logger.info("{app_name}: ERROR Scenario,Post RDS write,Updating Dynamo Log is started".format(app_name=app_name))
        for i in range(0, fetched_records_count):
            record = records[i]
            v_key_val = record["ID-Key"]
            v_raw_ingest_start_time = record["raw_ingest_start_time"]
            
            update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                                'rds_target_table': v_target_table_name, 'rds_error': v_error_short,
                                'rds_data_count': df_read_s3_cnt, 'rds_start_time': v_rds_start_time,
                                'glue_rds_job_id': job_id, 'glue_rds_job_run_id': job_run_id}
            response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
            logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))
        logger.info("{app_name}: ERROR Scenario, Post RDS write,Updating Dynamo Log is finished".format(app_name=app_name))

    if v_error != "":
        utility_modules.message_content(rds_update_items, v_error, v_layer_type,v_env)
        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name, v_error=v_error))

    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name, v_config_key=v_config_key))
    job.commit()
