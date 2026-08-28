import sys
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.sql import SparkSession
from pyspark.sql.types import StructType, StructField, StringType
from pyspark.sql.functions import expr, input_file_name, lit
import datetime

import utility_modules

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME'])


def convert_2_spark_schema(v_schema_str):
    schema_list = []
    v_schema_dict = eval(v_schema_str)
    print("dict", v_schema_dict, type(v_schema_dict))
    for key, value in v_schema_dict.items():
        print("key:{} value:{}".format(key, value))
        struct_field = StructField("{}".format(key), value, True)
        print("StructField:", struct_field)
        schema_list.append(struct_field)

    print(schema_list)
    return StructType(schema_list)


def tsv2csv_processing(v_config_key):

    v_env=args['ENV'].lower().strip()
    print("v_env=",v_env)
    AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV,APP = utility_modules.get_aws_paramteres(v_env)
    
    ######################################################################################################
    current_ts = datetime.datetime.now()
    v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day
    current_ts_formatted2=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    v_process_start_time = current_ts_formatted2
    current_ts_formatted=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    print("current_ts_formatted=",current_ts_formatted)
    ######################################################################################################
    
    
    response = utility_modules.scan_dynamo_config_by_key(v_config_key)
    response_code = response['ResponseMetadata']['HTTPStatusCode']
    if response_code != 200:
        raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))

    config_records = response['Items']
    if len(config_records) != 1:
        raise ValueError(
            "scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records, config_records={}".format(
                config_records))

    config_record = config_records[0]
    app_name = config_record["app_name"]

    job_id = args['JOB_NAME']
    print("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
    job_run_id = args['JOB_RUN_ID']
    print("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))

    try:
        v_glue_wf_name = config_record['glue_wf_name'].format(APP=APP)
    except Exception:
        v_glue_wf_name = "NA"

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

    v_base_s3_output_path = config_record["base_s3_output_path"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
    v_special_datatype_casting_dict = config_record["special_datatype_casting_dict"]
    v_csv_schema = config_record["csv_schema"]
    v_expected_src_schema = config_record["expected_src_schema"]
    v_spark_schema = convert_2_spark_schema(config_record["spark_schema"])
    v_special_data_filter_expr = config_record["special_data_filter_expr"]
    v_process = config_record["RDS_pickup_location"]
    v_raw_file_ingestion_automated = config_record["raw_file_ingestion_automated"]
    v_replace_columns_character_dict = config_record["replace_columns_character_dict"]

    try:
        v_header = bool(config_record['header'])
    except Exception:
        v_header = True

    try:
        v_delimiter = config_record['delimiter']
    except Exception:
        v_delimiter = ","

    try:
        v_inferschema = bool(config_record['inferschema'])
    except Exception:
        v_inferschema = False

    try:
        v_encoding = config_record['encoding']
    except Exception:
        v_encoding = "utf-8"

    try:
        v_drop_duplicates = bool(config_record['drop_duplicates'])
    except Exception:
        v_drop_duplicates = True

    v_per_file_max_record = config_record["per_file_max_record"]

    if config_record["spark_write_mode"] == "":
        v_spark_write_mode = "append"
    else:
        v_spark_write_mode = config_record["spark_write_mode"]

    if config_record["files_output_count"] == "":
        v_files_output_count = 1
    else:
        v_files_output_count = int(config_record["files_output_count"])

    current_ts = datetime.datetime.now()
    print(current_ts)

    spark = SparkSession.builder.appName(app_name).getOrCreate()
    glueContext = GlueContext(spark)
    logger = glueContext.get_logger()
    job = Job(glueContext)
    job.init(args['JOB_NAME'], args)
    logger.info("{app_name}: Master Job starting..for config-Key: {v_config_key} ".format(app_name=app_name,
                                                                                          v_config_key=v_config_key))
    logger.info("{app_name}: v_args:{v_args}".format(app_name=app_name, v_args=args))

    try:
        if v_special_datatype_casting_dict == "":
            v_special_datatype_casting_dict = {}
    except Exception:
        v_special_datatype_casting_dict = {}

    ############################################### PRE-PROCESS LOGGING ACTIVITY STARTS #######################################################

    v_key_val_pattern = "{}-{}-".format(v_data_source, v_ingestion_subject)
    logger.info("{app_name}: v_key_val_pattern=[{v_key_val_pattern}]".format(app_name=app_name, v_key_val_pattern=v_key_val_pattern))

    new_s3_folders_files_list = []

    if v_raw_file_ingestion_automated.upper() == 'NOT_YET':
        v_source_location = config_record["source_location"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        v_bookmark_s3_location = config_record["bookmark_s3_location"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)

        v_source_location = v_source_location + "/{}/{}/".format(v_data_source, v_ingestion_subject)
        v_bookmark_s3_location = v_bookmark_s3_location + "/{}/{}/".format(v_data_source, v_ingestion_subject)
        logger.info(
            "{app_name}: v_source_location={v_source_location} & v_bookmark_s3_location={v_bookmark_s3_location}".format(
                app_name=app_name, v_source_location=v_source_location, v_bookmark_s3_location=v_bookmark_s3_location))

        new_s3_folders_files_list = utility_modules.get_new_s3_folders_files_list(v_source_location, v_bookmark_s3_location)
        logger.info("{app_name}: new_s3_folders_files_list={new_s3_folders_files_list}".format(app_name=app_name, new_s3_folders_files_list=new_s3_folders_files_list))

        # new_s3_folders_list = list(set([e.split(e.split("/")[-1])[0] for e in new_s3_folders_files_list]))
        # logger.info("{app_name}: new_s3_folders_list={new_s3_folders_list}".format(app_name=app_name, new_s3_folders_list=new_s3_folders_list))

        ############################################### PRE-PROCESS LOGGING ACTIVITY(Insert) STARTS #######################################################

        v_key_val = "{}-{}-{}".format(v_data_source, v_ingestion_subject, current_ts_formatted2)
        logger.info("{app_name}: v_key_val=[{v_key_val}]".format(app_name=app_name, v_key_val=v_key_val))

        params_dict = {'data_source': v_data_source, 'ingestion_subject': v_ingestion_subject, 'job_id': "",
                       'job_run_id': ""}

        metadata_initial_insert_dict_formed, v_key_val, v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(
            params_dict)
        logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(
            app_name=app_name, metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))

        ##customized update of dict metadata_initial_insert_dict_formed
        metadata_initial_insert_dict_formed['glue_process_job_id'] = job_id
        metadata_initial_insert_dict_formed['glue_process_job_run_id'] = job_run_id
        metadata_initial_insert_dict_formed['raw_folder_Name'] = new_s3_folders_files_list
        metadata_initial_insert_dict_formed['process_start_time'] = current_ts_formatted
        metadata_initial_insert_dict_formed['is_raw_ingested'] = "Yes"

        response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
        logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,
                                                                                               response_code=response_code))
        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
        fetched_records_count = 1
    else:
        v_source_location = "to_be_taken_from_dynamo@lfs-lh-gtn-execution-log.raw_folder_Name"

        response_code, records = utility_modules.scan_process_log(v_key_val_pattern, v_process)
        logger.info("{app_name}: scan_process_log response_code: {response_code} ".format(app_name=app_name,
                                                                                          response_code=response_code))

        fetched_records_count = len(records)
        logger.info(
            "{app_name}: Fetched metadata process-records(fetched_records_count={fetched_records_count}): {records} ".format(
                app_name=app_name, fetched_records_count=fetched_records_count, records=records))

    ###########################################################################################################

    if fetched_records_count == 0 and v_raw_file_ingestion_automated.upper() != 'NOT_YET':
        logger.warn(
            "{app_name}: Since no process log records have got fetched, Master Job will EXIT..for config-Key:{v_config_key}!!".format(
                app_name=app_name, v_config_key=v_config_key))

    else:
        logger.warn("{app_name}: Master Job will Continue..for config-Key:{v_config_key}!!".format(app_name=app_name,
                                                                                                   v_config_key=v_config_key))

        if fetched_records_count == 1 and v_raw_file_ingestion_automated.upper() == 'NOT_YET':
            logger.info(
                "{app_name}: No process log records have got fetched, However new_s3_folders_files_list is taken from metadata config, for config-Key:{v_config_key}!!".format(
                    app_name=app_name, v_config_key=v_config_key))
            v_distinct_paths_to_read = new_s3_folders_files_list  # new_s3_folders_list

        else:
            ###########################################################################################################
            logger.info(
                "{app_name}: Consolidating all of the paths, for config-Key:{v_config_key}!!".format(app_name=app_name,
                                                                                                     v_config_key=v_config_key))
            v_data_source_actual = v_config_key.split("-")[0]
            v_output_path = "{}/{}/year={}/month={}/day={}/".format(v_base_s3_output_path,v_ingestion_subject, v_year, v_month, v_day)

            logger.info(
                "{app_name}: S3 v_output_path: {v_output_path}".format(app_name=app_name, v_output_path=v_output_path))
            v_error_list = []

            for i in range(0, fetched_records_count):
                record = records[i]
                v_key = record["ID-Key"]
                v_raw_ingest_start_time = record["raw_ingest_start_time"]
                v_raw_folder_Name = record["raw_folder_Name"]
                v_raw_file_name = record["raw_file_name"]
                print(v_raw_folder_Name, v_raw_file_name)
                if not v_raw_folder_Name.startswith('s3://'):
                    v_raw_file_name_full = 's3://' + v_raw_folder_Name + v_raw_file_name
                else:
                    v_raw_file_name_full = v_raw_folder_Name + v_raw_file_name
                logger.info(
                    "{app_name}: C processing v_raw_file_name_full:{v_raw_file_name_full}!!".format(app_name=app_name, v_raw_file_name_full=v_raw_file_name_full))

                ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
                v_error = ""
                v_error_short = ""
                v_layer_type = "PROCESS"
                process_update_items = {'id_key': v_config_key, 'glue_process_job_id': job_id, 'glue_process_job_run_id': job_run_id, 'glue_wf_name': v_glue_wf_name, 'process_folder_name': v_output_path, 'process_file_name': 'NA', 'expected_schema': v_expected_src_schema, 'src_file_name': v_raw_file_name_full,'incoming_schema':'NA'}
                ######################################################################################################

                try:
                    logger.info("{app_name}: Starting S3 data Fetch".format(app_name=app_name))

                    df_read_s3 = spark.read.schema(v_spark_schema) \
                        .format("csv") \
                        .option("header", "False") \
                        .option("inferSchema", v_inferschema) \
                        .option("delimiter", v_delimiter) \
                        .option("encoding", v_encoding) \
                        .load([v_raw_file_name_full])

                    v_1st_column_name = df_read_s3.columns[0]
                    v_2nd_column_name = df_read_s3.columns[1]  # "Paid or Reversal"

                    main_dataset = df_read_s3.filter(expr(""" `{v_2nd_column_name}` is not null AND upper(`{v_2nd_column_name}`) <> upper('{v_2nd_column_name}') """.format(
                            v_2nd_column_name=v_2nd_column_name)))

                    header_dataset = df_read_s3.filter(expr(""" `{v_2nd_column_name}` is null AND (not regexp_like(`{v_1st_column_name}`,'{v_1st_column_name}|TOTALS:|The information contained')) """.format(
                            v_2nd_column_name=v_2nd_column_name, v_1st_column_name=v_1st_column_name)))

                    logger.info("{app_name}: Schema_display={schema_display}".format(app_name=app_name, schema_display=main_dataset.schema))

                    rows = [list(row) for row in header_dataset.select(v_1st_column_name).collect()]
                    print("ROWS_list=", rows)
                    print("------------------------------------>")
                    v_billing_dtl, v_data_source, v_voucher_type, v_activity_dt_range, v_invoice_id = rows[0][0], \
                                                                                                      rows[1][0], \
                                                                                                      rows[2][0], \
                                                                                                      rows[3][0], \
                                                                                                      rows[4][0].split(":")[1].lstrip().rstrip()

                    logger.info("{app_name}: variable values are: v_billing_dtl={v_billing_dtl} ,v_data_source={v_data_source}, v_voucher_type={v_voucher_type}, v_activity_dt_range={v_activity_dt_range}, v_invoice_id={v_invoice_id} ".format(
                            app_name=app_name, v_billing_dtl=v_billing_dtl, v_data_source=v_data_source,
                            v_voucher_type=v_voucher_type, v_activity_dt_range=v_activity_dt_range,
                            v_invoice_id=v_invoice_id))

                    v_activity_start_dt = v_activity_dt_range.split(":")[1].split("-")[0].lstrip().rstrip()
                    v_activity_end_dt = v_activity_dt_range.split(":")[1].split("-")[1].lstrip().rstrip()
                    logger.info("{app_name}: variable values are: v_activity_start_dt={v_activity_start_dt}, v_activity_end_dt={v_activity_end_dt}".format(
                            app_name=app_name, v_activity_start_dt=v_activity_start_dt,
                            v_activity_end_dt=v_activity_end_dt))

                    df_read_s3 = main_dataset.withColumn("billing_detail", lit(v_billing_dtl)) \
                        .withColumn("data_source", lit(v_data_source)) \
                        .withColumn("voucher_type", lit(v_voucher_type)) \
                        .withColumn("activity_start_dt", lit(v_activity_start_dt)) \
                        .withColumn("activity_end_dt", lit(v_activity_end_dt)) \
                        .withColumn("invoice_id", lit(v_invoice_id)) \
                        .withColumn("input_file_name", input_file_name())

                    logger.info("{app_name}: schema_display={schema_display}".format(app_name=app_name, schema_display=df_read_s3.schema))

                    logger.info("{app_name}: data schema:{v_schema}".format(app_name=app_name, v_schema=df_read_s3.schema))

                    df_read_s3_cnt = df_read_s3.count()
                    logger.info("{app_name}: df_read_s3_cnt={df_read_s3_cnt}".format(app_name=app_name, df_read_s3_cnt=df_read_s3_cnt))
                    logger.info("{app_name}: Ending Source data Read Df preparation".format(app_name=app_name))

                    process_update_items['incoming_schema'] = ",".join(df_read_s3.columns)

                    if v_drop_duplicates:
                        df_read_s3 = df_read_s3.dropDuplicates(*[main_dataset.columns])

                    logger.info("{app_name}: Schema check, schema_display={schema_display}".format(app_name=app_name, schema_display=df_read_s3.schema))
                    df_read_s3_cnt = df_read_s3.count()
                    logger.info("{app_name}: Post Bad data filtration, df_read_s3_cnt={df_read_s3_cnt}".format(
                            app_name=app_name, df_read_s3_cnt=df_read_s3_cnt))

                    if v_expected_src_schema != "":
                        logger.info("{app_name}: Schema is defined Hence selecting those columns only, v_expected_src_schema:{v_expected_src_schema}".format(app_name=app_name, v_expected_src_schema=v_expected_src_schema))
                        v_columns_list = v_expected_src_schema.split(",")
                        df_read_s3 = df_read_s3.select(*v_columns_list)
                        logger.info("{app_name}: Defined Schema wise columns got selected".format(app_name=app_name))

                    if v_csv_schema != "":
                        v_new_column_name_list = v_csv_schema.split(",")
                        logger.info("{app_name}: NEW SCHEMA Column names-sequence, being assigned are:{v_new_column_name_list}".format(app_name=app_name, v_new_column_name_list=v_new_column_name_list))
                        df_read_s3 = df_read_s3.toDF(*v_new_column_name_list)

                    logger.info("{app_name}: v_rds_schema from configuration applied on the DF:".format(app_name=app_name))

                    if v_replace_columns_character_dict != {}:
                        logger.info("{app_name}: Starting replace given character(s) from column(s) as per the input Configuration: v_replace_columns_character_dict={v_replace_columns_character_dict}".format(app_name=app_name, v_replace_columns_character_dict=v_replace_columns_character_dict))
                        for e in v_replace_columns_character_dict.keys():
                            df_read_s3 = df_read_s3.withColumn("{}".format(e), expr(""" regexp_replace(`{}`,r'{}','') """.format(e, v_replace_columns_character_dict[e])))

                    if v_special_datatype_casting_dict != {}:
                        logger.info("{app_name}: Starting Special dataType casting as per the input Configuration: v_special_datatype_casting_dict={v_special_datatype_casting_dict}".format(app_name=app_name, v_special_datatype_casting_dict=v_special_datatype_casting_dict))
                        for e in v_special_datatype_casting_dict.keys():
                            v_casted_expr = "cast(`" + e + "` as " + v_special_datatype_casting_dict[e] + ")"
                            df_read_s3 = df_read_s3.withColumn("{}".format(e), expr(""" {} """.format(v_casted_expr)))

                        logger.info("{app_name}: Post Casting changes, df_read_s3_schema:{df_read_s3_schema}".format(
                            app_name=app_name, df_read_s3_schema=df_read_s3.schema))

                    coalesce_cnt = int(df_read_s3_cnt // v_per_file_max_record + 1)
                    logger.info("{app_name}: coalesce_cnt={coalesce_cnt}".format(app_name=app_name, coalesce_cnt=coalesce_cnt))
                    logger.info("{app_name}: Starting data write onto Processing Zone".format(app_name=app_name))

                    df_read_s3.coalesce(coalesce_cnt) \
                        .write \
                        .format("csv") \
                        .option("header", True) \
                        .option("delimiter", ",") \
                        .mode(v_spark_write_mode) \
                        .option("nullValue", "") \
                        .option("treatEmptyValuesAsNulls", "true") \
                        .save(v_output_path)
                    logger.info("{app_name}: Write completed ".format(app_name=app_name))

                    process_update_items['process_file_name'] = v_output_path + "*"

                    if v_raw_file_ingestion_automated == 'Not_Yet':
                        if new_s3_folders_files_list != []:
                            logger.info("{app_name}: Calling write_new_s3_folders_files_list to UPDATE the bookmark location, at: {v_bookmark_s3_location}".format(
                                    app_name=app_name, v_bookmark_s3_location=v_bookmark_s3_location))
                            response = utility_modules.write_new_s3_folders_files_list(v_bookmark_s3_location, new_s3_folders_files_list)
                        else:
                            logger.info("{app_name}: Empty new_s3_folders_files_list (No New files detected), hence Bookmark was not needed to be updated..!!".format(app_name=app_name))

                except Exception as e:
                    v_error = str(e)
                    v_output_path = ""
                    df_read_s3_cnt = 0
                    logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name, v_error=v_error))

                ############################################### POST-PROCESS LOGGING ACTIVITY STARTS #######################################################
                if len(v_error) > 500:
                    try:
                        logger.error("{app_name}: Since ERROR string is more than 500 characters,Trying to parse the error, error:{e}".format(app_name=app_name, e=e))
                        v_error_short = v_error.split("Caused by:")[1].split("at ")[0]
                    except Exception as e1:
                        logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name, e=e1))
                        try:
                            v_error_short = v_error.split("Trace:")[1].split("Exception:")[1]
                        except Exception as e2:
                            logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name, e=e1))
                            v_error_short = v_error[:500]
                    v_error_list.append(v_error_short)
                elif len(v_error) > 0:
                    v_error_short = v_error
                    v_error_list.append(v_error_short)

                v_process_folder_name = v_output_path
                v_process_data_count = df_read_s3_cnt

                if v_raw_file_ingestion_automated == 'Not_Yet':
                    logger.info("{app_name}: KEY & Sort key obtained differently for this case".format(app_name=app_name))
                else:
                    v_key_val = v_key

                update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                                    'glue_process_job_id': job_id, 'glue_process_job_run_id': job_run_id,
                                    'process_folder_name': v_process_folder_name, 'process_error': v_error_short,
                                    'process_data_count': v_process_data_count,'process_start_time':v_process_start_time}
                response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
                logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(
                        app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))

            if len(v_error_list) != 0:
                utility_modules.message_content(process_update_items, v_error, v_layer_type,v_env)
                raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging has been done): {v_error}".format(app_name=app_name, v_error=v_error))

    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name, v_config_key=v_config_key))
    job.commit()