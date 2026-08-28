import sys
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.sql import SparkSession, DataFrame
from pyspark.sql.types import *
from pyspark.sql.functions import expr, input_file_name
from functools import reduce

import datetime
import pandas as pd

import utility_modules

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME'])


# Auxiliary functions
def equivalent_type(f):
    if f == 'datetime64[ns]':
        return TimestampType()
    elif f == 'int64':
        return LongType()
    elif f == 'int32':
        return IntegerType()
    elif f == 'float64':
        return DoubleType()
    elif f == 'float32':
        return FloatType()
    else:
        return StringType()


def define_structure(column_name, format_type):
    try:
        typo = equivalent_type(format_type)
    except:
        typo = StringType()
    return StructField(column_name, typo)


# Given pandas dataframe, it will return a spark's schema.
def pandas_to_spark_schema(pandas_df):
    columns = list(pandas_df.columns)
    types = list(pandas_df.dtypes)
    struct_list = []
    for column, typo in zip(columns, types):
        struct_list.append(define_structure(column, typo))
    return StructType(struct_list)


def excel_parsing(v_config_key):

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
            "scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(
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

    app_name = config_record["app_name"]
    secret_name = config_record["secret_name"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
    region_name = config_record["secret_region_name"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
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
    v_query = config_record["query"]
    v_csv_schema = config_record["csv_schema"]
    v_expected_src_schema = config_record["expected_src_schema"]
    v_incremental_fetch_expr = config_record["incremental_fetch_expr"]
    v_special_data_filter_expr = config_record["special_data_filter_expr"]
    v_target_table_name = config_record["target_table_name"]
    v_process = config_record["RDS_pickup_location"]
    v_raw_file_ingestion_automated = config_record["raw_file_ingestion_automated"]
    worksheet_names_list = config_record["worksheet_names_list"]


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
    logger.info("{app_name}: v_key_val_pattern=[{v_key_val_pattern}]".format(app_name=app_name,
                                                                             v_key_val_pattern=v_key_val_pattern))

    new_s3_folders_files_list = []

    if v_raw_file_ingestion_automated.upper() == 'NOT_YET':
        v_source_location = config_record["source_location"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        v_bookmark_s3_location = config_record["bookmark_s3_location"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)

        v_source_location = v_source_location + "/{}/{}/".format(v_data_source, v_ingestion_subject)
        v_bookmark_s3_location = v_bookmark_s3_location + "/{}/{}/".format(v_data_source, v_ingestion_subject)
        logger.info(
            "{app_name}: v_source_location={v_source_location} & v_bookmark_s3_location={v_bookmark_s3_location}".format(
                app_name=app_name, v_source_location=v_source_location, v_bookmark_s3_location=v_bookmark_s3_location))

        new_s3_folders_files_list = utility_modules.get_new_s3_folders_files_list(v_source_location,
                                                                                  v_bookmark_s3_location)
        logger.info("{app_name}: new_s3_folders_files_list={new_s3_folders_files_list}".format(app_name=app_name,
                                                                                               new_s3_folders_files_list=new_s3_folders_files_list))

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
            "{app_name}: Since, no process log records have got fetched, Master Job will EXIT..for config-Key:{v_config_key}!!".format(
                app_name=app_name, v_config_key=v_config_key))

    else:
        logger.warn("{app_name}: Master Job will Continue..for config-Key:{v_config_key}!!".format(app_name=app_name,
                                                                                                   v_config_key=v_config_key))

        if fetched_records_count == 1 and v_raw_file_ingestion_automated.upper() == 'NOT_YET':
            logger.info(
                "{app_name}: No process log records have got fetched,However new_s3_folders_files_list is taken from metadata config,for config-Key:{v_config_key}!!".format(
                    app_name=app_name, v_config_key=v_config_key))
            v_distinct_paths_to_read = new_s3_folders_files_list  # new_s3_folders_list

        else:
            ###########################################################################################################
            v_data_source_actual = v_config_key.split("-")[0]
            v_ingestion_subject_actual = v_config_key.split("-")[1]
            v_output_path = "{}/{}/year={}/month={}/day={}/".format(v_base_s3_output_path,v_ingestion_subject_actual, v_year, v_month, v_day)

            logger.info(
                "{app_name}: Consolidating all of the Paths ,for config-Key:{v_config_key}!!".format(app_name=app_name,
                                                                                                     v_config_key=v_config_key))
            folders_dict_to_process = {}
            for i in range(0, fetched_records_count):
                record = records[i]
                v_key = record["ID-Key"]
                v_raw_ingest_start_time = record["raw_ingest_start_time"]
                v_raw_folder_Name = record["raw_folder_Name"]
                print(v_raw_folder_Name)
                if not v_raw_folder_Name.startswith('s3://'):
                    v_raw_folder_Name = 's3://' + v_raw_folder_Name
                print(v_raw_folder_Name)
                try:
                    folders_dict_to_process[v_raw_folder_Name] += 1
                except Exception:
                    folders_dict_to_process[v_raw_folder_Name] = 1

            v_distinct_paths_to_read = list(folders_dict_to_process.keys())

        logger.info(
            "{app_name}: Consolidated all of the Paths i.e.v_distinct_paths_to_read:{v_distinct_paths_to_read}!!".format(
                app_name=app_name, v_distinct_paths_to_read=v_distinct_paths_to_read))

        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
        v_error = ""
        v_layer_type = "PROCESS"
        process_update_items = {'id_key': v_config_key, 'glue_process_job_id': job_id, 'glue_process_job_run_id': job_run_id, 'glue_wf_name': v_glue_wf_name, 'process_folder_name': v_output_path,
                                'process_file_name': 'NA', 'expected_schema': v_expected_src_schema, 'src_file_name': 'NA','incoming_schema':'NA'}
        ######################################################################################################
        if v_distinct_paths_to_read == []:
            logger.info("{app_name}: NEW RAW DATA FILEs list is empty,so can process-log & exit : {v_distinct_paths_to_read}".format(
                    app_name=app_name, v_distinct_paths_to_read=v_distinct_paths_to_read))
            df_read_s3_cnt = 0
            v_output_path = ""
        else:
            logger.info("{app_name}: Source data would be fetched using s3 scan from : {v_distinct_paths_to_read}".format(
                    app_name=app_name, v_distinct_paths_to_read=v_distinct_paths_to_read))
            try:

                if len(worksheet_names_list) > 0:
                    logger.info("{app_name}: we do have a worksheet_names_list :{worksheet_names_list} with some elements".format(app_name=app_name, worksheet_names_list=worksheet_names_list))
                else:
                    raise ValueError("{app_name}: worksheet_names_list :{worksheet_names_list}".format(app_name=app_name, worksheet_names_list=worksheet_names_list))
    
    
                logger.info("{app_name}: Starting S3 data Fetch".format(app_name=app_name))
                spark_dfs = []
                files_name_list = []

                ###################################################################
                data_to_exclude_list = ['Invoiced Rebate'
                    , 'Current Quarter'
                    , 'Prior Period Adjustment'
                    , 'Total Rebate'
                    , 'Paid vs. Invoice Variance'
                    , 'Percentage Change Qtr/Qtr '
                    , 'Percentage Change Qtr/Qtr']

                df_melted_dollars_cols_new = ['ProductType', 'State', 'column_name', 'rebate_dollars']
                df_melted_units_cols_new = ['ProductType', 'State', 'column_name', 'rebate_units']
                ###################################################################

                for file_or_folder in v_distinct_paths_to_read:
                    if not (file_or_folder.endswith('.xls') or file_or_folder.endswith('.xlsx')):
                        logger.info("{app_name}: folder name:{file_or_folder}".format(app_name=app_name, file_or_folder=file_or_folder))
                        files_name_list.extend(utility_modules.get_s3_folders_files_list(file_or_folder))
                        logger.info("{app_name}: files list:{files_name_list}".format(app_name=app_name, files_name_list=files_name_list))
                    else:
                        files_name_list.extend(file_or_folder)
                        logger.info("{app_name}: files list:{files_name_list}".format(app_name=app_name, files_name_list=files_name_list))

                process_update_items['src_file_name'] = files_name_list
                
                for file in files_name_list:
                    logger.info("{app_name}: file to read:{file}".format(app_name=app_name, file=file))
                    
                    state=file.split("/")[-1].split(" ")[0].split("_")[1].strip()
                    logger.info("{app_name}: Processing for STATE:{state}".format(app_name=app_name, state=state))
                    
                    # ProductType State rebate_dollars  rebate_units   Qtr
                    dummy_data = {'ProductType': ['dummy'],
                                  'State': ['dummy'],
                                  'rebate_dollars': [0],
                                  'rebate_units': [0],
                                  'Qtr': ['dummy']
                                  }

                    result = pd.DataFrame(dummy_data)
                    logger.info("{app_name}: result df:{result}".format(app_name=app_name, result=result))
                    
                    ##try:
                    ##    logger.info("{app_name}: Trying with worksheet_name_0:{worksheet_name_0}".format(app_name=app_name, worksheet_name_0=worksheet_name_0))
                    ##    df_xl_op = pd.read_excel(file, sheet_name=worksheet_name_0, header=None)
                    ##except Exception as e:
                    ##    logger.error("{app_name}:Exception catched, means the worksheet is absent in the main workbook, hence trying with SPACE Trim approach,error:{e}".format(app_name=app_name,e=e))
                    ##    try:
                    ##        logger.info("{app_name}: Re-Trying with worksheet_name_1:{worksheet_name_1}".format(app_name=app_name, worksheet_name_1=worksheet_name_1))
                    ##        df_xl_op = pd.read_excel(file, sheet_name=worksheet_name_1, header=None)
                    ##    except Exception as e1:
                    ##        logger.error("{app_name}:Exception catched again, means this trimmed worksheet is also absent in the main workbook, hence trying with 3rd approach,error:{e}".format(app_name=app_name,e=e1))
                    ##        worksheet_name = "Payment Historical Trend - Subm"
                    
                    global df_xl_op
                    
                    for i in range(len(worksheet_names_list)):
                        worksheet_name=worksheet_names_list[i]
                        try:
                            logger.info("{app_name}: Trying with worksheet_name:{worksheet_name}".format(app_name=app_name, worksheet_name=worksheet_name))
                            df_xl_op = pd.read_excel(file, sheet_name=worksheet_name, header=None)
                            break
                        except Exception as e:
                            logger.error("{app_name}:Exception catched, means the worksheet [{worksheet_name}] is absent in the main workbook in file:{file}, hence will retry with the next worksheet name,error:{e}".format(app_name=app_name,worksheet_name=worksheet_name,file=file,e=e))
                            if i+1 == len(worksheet_names_list):
                                logger.error("{app_name}:Final Exception catched, means None of the configured worksheet names worksheet_names_list={worksheet_names_list} are present in the main workbook in file:{file}, Hence error:{e}".format(app_name=app_name,worksheet_names_list=worksheet_names_list,file=file,e=e))
                                v_error = str(e)
                                raise ValueError("{app_name}:Final Exception catched, means None of the configured worksheet names worksheet_names_list={worksheet_names_list} are present in the main workbook in file:{file}, Hence error:{e}".format(app_name=app_name,worksheet_names_list=worksheet_names_list,file=file,e=e))
                                
                    # Drop rows with all null values
                    df_xl_op = df_xl_op.dropna(how='all')

                    # Drop columns with all null values
                    df_xl_op = df_xl_op.dropna(axis=1, how='all')

                    ## Assigning new column names to all of the columns which are remaining, post clean up from the preceding drop columns
                    len_columns = len(df_xl_op.columns)
                    new_columns = ['c' + str(i) for i in range(len_columns)]
                    df_xl_op.columns = new_columns

                    # Dropping records where 1st column(c0) value is null
                    df_xl_op = df_xl_op[~df_xl_op['c0'].isna()]

                    # Creating a new column "State" with a default value of respective "State" in upperCase 
                    df_xl_op['State'] = state.upper()

                    # Filter out the unrequired rows, where 1st column values are falling into the LIST:data_to_exclude_list
                    filtered_df = df_xl_op[~df_xl_op['c0'].isin(data_to_exclude_list)]

                    # Select distinct records based on all columns & reset the index 
                    distinct_df = filtered_df.drop_duplicates().reset_index(drop=True)

                    # Get the index of the record where 'c0' column value is 'Paid Units' 
                    # (One assumption is considered here: the "Pais Units" position is fixed in the sheet)
                    index_of_paid_units = distinct_df.loc[distinct_df['c0'] == 'Paid Units'].index[0]
                    logger.info("{app_name}: index_of_paid_units:{index_of_paid_units}".format(app_name=app_name, index_of_paid_units=index_of_paid_units))

                    # Get the total number of records using the shape attribute
                    total_records = distinct_df.shape[0]
                    logger.info("{app_name}: total_records:{total_records}".format(app_name=app_name, total_records=total_records))

                    # Filter the input dataset to keep only the Last rows for "rebate_units" based on position
                    filtered_df_rebate_units = distinct_df.tail(total_records - index_of_paid_units).rename(columns={'rebate_dollars_y': 'Qtr', 'rebate_dollars_x': 'rebate_dollars'})

                    # Filter the input dataset to keep only the first n rows for "rebate_dollars" based on position
                    filtered_df_rebate_dollars = distinct_df.head(index_of_paid_units)

                    length_filtered_df_rebate_dollars = len(filtered_df_rebate_dollars.columns)
                    logger.info("{app_name}: length_filtered_df_rebate_dollars:{length_filtered_df_rebate_dollars}".format(app_name=app_name, length_filtered_df_rebate_dollars=length_filtered_df_rebate_dollars))

                    # Melt(TRANSPOSE) the DataFrame to stack the columns 'c1' to 'c13' into a 'variable' column
                    df_melted_dollars = pd.melt(filtered_df_rebate_dollars, id_vars=['c0', 'State'], value_vars=filtered_df_rebate_dollars.columns[1:length_filtered_df_rebate_dollars])

                    # Rename the columns
                    df_melted_dollars.columns = df_melted_dollars_cols_new

                    length_filtered_df_rebate_units = len(filtered_df_rebate_units.columns)
                    logger.info("{app_name}: length_filtered_df_rebate_units:{length_filtered_df_rebate_units}".format(app_name=app_name, length_filtered_df_rebate_units=length_filtered_df_rebate_units))

                    # Melt(TRANSPOSE) the DataFrame to stack the columns 'c1' to 'c13' into a 'variable' column
                    df_melted_units = pd.melt(filtered_df_rebate_units, id_vars=['c0', 'State'], value_vars=filtered_df_rebate_units.columns[1:length_filtered_df_rebate_units])

                    # Rename the columns
                    df_melted_units.columns = df_melted_units_cols_new

                    df_melted_combined_df = pd.merge(df_melted_dollars, df_melted_units, on=['ProductType', 'State', 'column_name'], how='left')
                    
                    
                    df_melted_combined_df['rebate_dollars'].fillna(0, inplace=True) # Replace NaN values with zeroes
                    df_melted_combined_df['rebate_dollars'].replace('-', 0, inplace=True) #post above replacement ,replacing standalone dashes(-)
                    
                    df_melted_combined_df['rebate_units'].fillna(0, inplace=True) # Replace NaN values with zeroes
                    df_melted_combined_df['rebate_units'].replace('-',0, inplace=True) #post above replacement ,replacing standalone dashes(-)
                    

                    df_melted_tenures = df_melted_combined_df[df_melted_combined_df['ProductType'] == 'Paid Rebate']
                    df_melted_tenures_no_duplicates = df_melted_tenures.drop(columns=['ProductType', 'State']).drop_duplicates(subset=['column_name', 'rebate_dollars'])
                    df_melted_tenures_no_duplicates = df_melted_tenures_no_duplicates[~df_melted_tenures_no_duplicates['rebate_dollars'].isna()]

                    df_melted_values = df_melted_combined_df[df_melted_combined_df['ProductType'] != 'Paid Rebate']

                    result_df = pd.merge(df_melted_values, df_melted_tenures_no_duplicates, on='column_name', how='left') \
                        .drop(columns=['column_name', 'rebate_units_y']) \
                        .rename(columns={'rebate_dollars_y': 'Qtr', 'rebate_dollars_x': 'rebate_dollars', 'rebate_units_x': 'rebate_units'}) \
                        .sort_values(by=['State', 'ProductType', 'Qtr'], ascending=[True, True, True])

                    result_df = result_df[result_df['Qtr'] != 0]

                    # Concatenate (union all) DataFrames
                    result = pd.concat([result, result_df], ignore_index=True)

                    final_result_to_write = result[result['ProductType'] != 'dummy']

                    # add new column
                    final_result_to_write["input_file_name"] = file

                    spark_dfs.append(spark.createDataFrame(final_result_to_write, pandas_to_spark_schema(final_result_to_write)))

###################################################################################################

                df_read_s3 = reduce(DataFrame.union, spark_dfs)

                logger.info("{app_name}: schema_display={schema_display}".format(app_name=app_name, schema_display=df_read_s3.schema))

                logger.info("{app_name}: data schema:{v_schema}".format(app_name=app_name, v_schema=df_read_s3.schema))

                df_read_s3_cnt = df_read_s3.count()
                logger.info("{app_name}: df_read_s3_cnt={df_read_s3_cnt}".format(app_name=app_name, df_read_s3_cnt=df_read_s3_cnt))
                logger.info("{app_name}: Ending Source data Read Df preparation".format(app_name=app_name))

                process_update_items['incoming_schema'] = ",".join(df_read_s3.columns)

                if v_drop_duplicates:
                    df_read_s3 = df_read_s3.dropDuplicates(*[df_read_s3.columns])

                logger.info("{app_name}: Schema check, schema_display={schema_display}".format(app_name=app_name, schema_display=df_read_s3.schema))
                df_read_s3_cnt = df_read_s3.count()
                logger.info(
                    "{app_name}: Post Bad data filtration, df_read_s3_cnt={df_read_s3_cnt}".format(
                        app_name=app_name, df_read_s3_cnt=df_read_s3_cnt))

                if v_expected_src_schema != "":
                    logger.info("{app_name}: Schema is defined Hence selecting those columns only,v_expected_src_schema:{v_expected_src_schema}".format(
                            app_name=app_name, v_expected_src_schema=v_expected_src_schema))
                    v_columns_list = v_expected_src_schema.split(",")
                    v_columns_list.append("raw_input_file_name")
                    logger.info("{app_name}: raw_input_file_name is include for record level tracing,v_columns_list:{v_columns_list}".format(
                            app_name=app_name, v_columns_list=v_columns_list))
                    df_read_s3 = df_read_s3.select(*v_columns_list)
                    logger.info("{app_name}: Defined Schema wise columns got selected".format(app_name=app_name))

                if v_csv_schema != "":
                    v_new_column_name_list = v_csv_schema.split(",")
                    v_new_column_name_list.append("raw_input_file_name")
                    logger.info(
                        "{app_name}: NEW SCHEMA Column names-sequence, being assigned are:{v_new_column_name_list}".format(
                            app_name=app_name, v_new_column_name_list=v_new_column_name_list))
                    df_read_s3 = df_read_s3.toDF(*v_new_column_name_list)

                logger.info("{app_name}: v_rds_schema from configuration applied on the DF:".format(app_name=app_name))

                if v_special_datatype_casting_dict != {}:
                    logger.info(
                        "{app_name}: Starting Special dataType casting as per the input Configuration: v_special_datatype_casting_dict={v_special_datatype_casting_dict}".format(app_name=app_name, v_special_datatype_casting_dict=v_special_datatype_casting_dict))
                    for e in v_special_datatype_casting_dict.keys():
                        v_casted_expr = "cast(`" + e + "` as " + v_special_datatype_casting_dict[e] + ")"
                        df_read_s3 = df_read_s3.withColumn("{}".format(e), expr(""" {} """.format(v_casted_expr)))

                    logger.info("{app_name}: Post Casting changes, df_read_s3_schema:{df_read_s3_schema}".format(
                        app_name=app_name, df_read_s3_schema=df_read_s3.schema))

                coalesce_cnt = int(df_read_s3_cnt // v_per_file_max_record + 1)
                logger.info(
                    "{app_name}: coalesce_cnt={coalesce_cnt}".format(app_name=app_name, coalesce_cnt=coalesce_cnt))
                logger.info("{app_name}: Starting data write onto Processing Zone".format(app_name=app_name))

                df_read_s3.coalesce(coalesce_cnt).write.format("csv").option("header", True).option("delimiter",",").mode(v_spark_write_mode) \
                    .option("nullValue", "") \
                    .option("treatEmptyValuesAsNulls", "true") \
                    .save(v_output_path)
                logger.info("{app_name}: Write completed ".format(app_name=app_name))

                process_update_items['process_file_name'] = v_output_path + "*"

                if v_raw_file_ingestion_automated.upper() == 'NOT_YET':
                    if new_s3_folders_files_list != []:
                        logger.info(
                            "{app_name}: Calling write_new_s3_folders_files_list to UPDATE the bookmark location,at: {v_bookmark_s3_location}".format(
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
                logger.error(
                    "{app_name}: Since ERROR string is more than 500 characters,Trying to parse the error, error:{e}".format(
                        app_name=app_name, e=e))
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
        v_process_data_count = df_read_s3_cnt

        for i in range(0, fetched_records_count):
            if v_raw_file_ingestion_automated.upper() == 'NOT_YET':
                logger.info("{app_name}: KEY & Sort key obtained differently for this case".format(app_name=app_name))
            else:
                record = records[i]
                v_key_val = record["ID-Key"]
                v_raw_ingest_start_time = record["raw_ingest_start_time"]

            update_info_dict = {'ID-Key': v_key_val, 'raw_ingest_start_time': v_raw_ingest_start_time,
                                'glue_process_job_id': job_id, 'glue_process_job_run_id': job_run_id,
                                'process_folder_name': v_process_folder_name, 'process_error': v_error_short,
                                'process_data_count': v_process_data_count,'process_start_time':v_process_start_time}
            response_code, attribute_changed_value = utility_modules.process_log_updation(update_info_dict, v_end_zone)
            logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(
                    app_name=app_name, response_code=response_code, attribute_changed_value=attribute_changed_value))

        if v_error != "":
            utility_modules.message_content(process_update_items, v_error, v_layer_type,v_env)
            raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name, v_error=v_error))

    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name, v_config_key=v_config_key))
    job.commit()