import sys
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.sql import SparkSession
from pyspark.sql.types import StructType, StructField, IntegerType ,LongType
from pyspark.sql.functions import sha2,concat_ws,expr,lit,col,input_file_name
import datetime
import utility_modules

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME'])


def data_dedup_incr_gen(v_config_key):

    ###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
    output_data_count=0
    fetched_records_count=0
    v_key_val,v_raw_ingest_start_time,v_zone,app_name="NA","NA","NA","NA"
    v_error = ""
    v_layer_type = "PROCESS"
    process_update_items = {'id_key': v_config_key, 'glue_process_job_id': v_config_key, 'glue_process_job_run_id': 'NA','app_name': 'NA',
                            'glue_wf_name': 'NA','process_file_name': 'NA', 'expected_schema': 'NA', 'incoming_schema': 'NA', 'src_file_name': 'NA'}
                                
    ############################################################################################################################################
    spark = SparkSession.builder.appName(app_name).getOrCreate()
    glueContext = GlueContext(spark)
    logger = glueContext.get_logger()
    
    try:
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
        response_code=response['ResponseMetadata']['HTTPStatusCode']
        if response_code != 200:
            raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))
        
        config_records=response['Items']
        if len(config_records) != 1:
            raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))
            
        config_record=config_records[0]
        app_name = config_record["app_name"]
        
        job_id = args['JOB_NAME']
        print("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))
        job_run_id = args['JOB_RUN_ID']
        print("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))
        
        try: v_glue_wf_name = config_record['glue_wf_name'].format(APP=APP)
        except Exception: v_glue_wf_name="NA"
        
        v_csv_schema = config_record["csv_schema"]
                
        process_update_items['glue_process_job_id']=job_id
        process_update_items['glue_process_job_run_id']=job_run_id
        process_update_items['app_name']=app_name
        process_update_items['glue_wf_name']=v_glue_wf_name
        process_update_items['expected_schema']=v_csv_schema
        
        
        v_data_source= config_record["source"]
        v_ingestion_subject = config_record["ingestion_subject"]
        v_process=config_record["RDS_pickup_location"]
        v_base_s3_output_path = config_record["base_s3_output_path"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        v_special_datatype_casting_dict = config_record["special_datatype_casting_dict"]

                
        #v_incremental_fetch_expr=config_record["incremental_fetch_expr"]
        v_datawrite_partition_dict=config_record["datawrite_partition_dict"]
        v_source_dedup_enabled=True if config_record["drop_duplicates"].upper() == "TRUE" else False
        
        v_per_file_max_record=config_record["per_file_max_record"]
        v_always_overwrite=True if config_record["always_overwrite"].upper() == "TRUE" else False
        nat_key_cols=config_record["nat_key_cols"]
        v_nat_key_cols=nat_key_cols.split(",")
        non_nat_key_cols=config_record["non_nat_key_cols"]
        v_non_nat_key_cols=non_nat_key_cols.split(",")
        v_raw_file_ingestion_automated=config_record["raw_file_ingestion_automated"] 
        
        v_zone = config_record["processing_zone"]
        v_starting_zone = v_zone
        if v_starting_zone.lower() == 'rds_start':
            v_end_zone = 'rds_end'
        elif v_starting_zone.lower() == 'process_start':
            v_end_zone = 'process_end'
        else:
            v_end_zone = v_zone
        
        
        if v_datawrite_partition_dict == {} or v_datawrite_partition_dict =="" :
            print("Partitioned write is disabled..!! for app_name={}".format(app_name))
            v_datawrite_partition_column=""
            v_all_required_columns= v_nat_key_cols + v_non_nat_key_cols
        else:
            print("Partitioned write is Enabled..!! for app_name={}".format(app_name))
            v_datawrite_partition_column = v_datawrite_partition_dict["DATAWRITE_PARTITION_COLUMN"] #"Period_Submitted_year"
            v_datawrite_partition_expr = v_datawrite_partition_dict["DATAWRITE_PARTITION_EXPR"]  #"substr(CAST(`Period Submitted` as string),1,4)"
            v_all_required_columns= list(set(v_nat_key_cols + v_non_nat_key_cols + [v_datawrite_partition_column]))
        
        if config_record["spark_write_mode"] == "":
            v_spark_write_mode="append"
        else:
            v_spark_write_mode=config_record["spark_write_mode"]
        
        if config_record["files_output_count"] == "":
            v_files_output_count=1
        else:
            v_files_output_count=int(config_record["files_output_count"])
            #v_files_output_count=config_record["files_output_count"]
        
        current_ts = datetime.datetime.now()
        print(current_ts)
        
            
        spark = SparkSession.builder.appName(app_name).getOrCreate()
        glueContext = GlueContext(spark)
        logger = glueContext.get_logger()
        job = Job(glueContext)
        job.init(args['JOB_NAME'], args)
        logger.info("{app_name}: Master Job starting..for config-Key: {v_config_key} ".format(app_name=app_name,v_config_key=v_config_key))
        logger.info("{app_name}: v_args:{v_args}".format(app_name=app_name,v_args=args))
        
        try: 
            if v_special_datatype_casting_dict== "":
                v_special_datatype_casting_dict={}
        except Exception: 
            v_special_datatype_casting_dict={}
        
        
        try: 
            v_dedup_order_by_col_expr=config_record["dedup_order_by_col_expr"]
            if v_dedup_order_by_col_expr== "":
                v_dedup_order_by_col_expr="null"
        except Exception: 
            v_dedup_order_by_col_expr="null"
            
        ############################################### PRE-PROCESS LOGGING ACTIVITY STARTS #######################################################
        
        
        v_key_val_pattern="{}-{}-".format(v_data_source,v_ingestion_subject.lower())
        logger.info("{app_name}: v_key_val_pattern=[{v_key_val_pattern}]".format(app_name=app_name, v_key_val_pattern=v_key_val_pattern))
        
        new_s3_folders_files_list=[]
        
        if v_raw_file_ingestion_automated.upper() == 'NOT_YET':
            v_source_location = config_record["source_location"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
            v_bookmark_s3_location = config_record["bookmark_s3_location"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
            
            v_source_location = v_source_location+"/{}/{}/".format(v_data_source,v_ingestion_subject)
            v_bookmark_s3_location = v_bookmark_s3_location+"/{}/{}/".format(v_data_source,v_ingestion_subject)
            logger.info("{app_name}: v_source_location={v_source_location} & v_bookmark_s3_location={v_bookmark_s3_location}".format(app_name=app_name, v_source_location=v_source_location,v_bookmark_s3_location=v_bookmark_s3_location))
            
        
            new_s3_folders_files_list= utility_modules.get_new_s3_folders_files_list(v_source_location,v_bookmark_s3_location)
            logger.info("{app_name}: new_s3_folders_files_list={new_s3_folders_files_list}".format(app_name=app_name, new_s3_folders_files_list=new_s3_folders_files_list))
            
            ############################################### PRE-PROCESS LOGGING ACTIVITY(Insert) STARTS #######################################################
           
            v_key_val="{}-{}-{}".format(v_data_source,v_ingestion_subject,current_ts_formatted2)
            logger.info("{app_name}: v_key_val=[{v_key_val}]".format(app_name=app_name, v_key_val=v_key_val))                                                                                    
            
            params_dict={'data_source': v_data_source,'ingestion_subject': v_ingestion_subject,'job_id': "",'job_run_id': ""}
            
            metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(params_dict)
            logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(app_name=app_name,metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))
            
            ##customized update of dict metadata_initial_insert_dict_formed
            metadata_initial_insert_dict_formed['glue_process_job_id']=job_id
            metadata_initial_insert_dict_formed['glue_process_job_run_id']=job_run_id
            metadata_initial_insert_dict_formed['raw_folder_Name']=new_s3_folders_files_list
            metadata_initial_insert_dict_formed['process_start_time']=current_ts_formatted    
            metadata_initial_insert_dict_formed['is_raw_ingested']="Yes"
            
            response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
            logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,response_code=response_code))    
            ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
            fetched_records_count=1
        else:
            v_source_location ="to_be_taken_from_dynamo@lfs-lh-gtn-execution-log.raw_folder_Name"
        
            response_code,records = utility_modules.scan_process_log(v_key_val_pattern,v_process)
            logger.info("{app_name}: scan_process_log response_code: {response_code} ".format(app_name=app_name,response_code=response_code))
            
            fetched_records_count=len(records)
            logger.info("{app_name}: Fetched metadata process-records(fetched_records_count={fetched_records_count}): {records} ".format(app_name=app_name,fetched_records_count=fetched_records_count,records=records))
        
        ###########################################################################################################
        v_output_path="{}/{}/year={}/month={}/day={}/".format(v_base_s3_output_path,v_ingestion_subject,v_year,v_month,v_day)
        v_temp_output_path="{}/temporary_data/{}/year={}/month={}/day={}/".format(v_base_s3_output_path,v_ingestion_subject,v_year,v_month,v_day)
        v_pre_existing_input_path="{}/{}/".format(v_base_s3_output_path,v_ingestion_subject)
        df_read_s3_cnt=0
        
        v_initial_load_flag=False
        logger.info("{app_name}: S3 v_output_path: {v_output_path}".format(app_name=app_name,v_output_path=v_output_path))
        ######################################################################################################
            
            
        if fetched_records_count == 0 and v_raw_file_ingestion_automated.upper() != 'NOT_YET':
            logger.warn("{app_name}: Since, no process log records have got fetched, Master Job will EXIT..for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))
        
        else:
            logger.warn("{app_name}: Master Job will Continue..for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))
            
            if fetched_records_count == 1 and v_raw_file_ingestion_automated.upper() == 'NOT_YET':
                logger.info("{app_name}: No process log records have got fetched,However new_s3_folders_files_list is taken from metadata config,for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))
                v_distinct_paths_to_read=new_s3_folders_files_list #new_s3_folders_list
                
            else:
                ###########################################################################################################
                logger.info("{app_name}: Consolidating all of the Paths ,for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))
                folders_dict_to_process={}
                for i in range(0,fetched_records_count):
                    record=records[i]
                    v_key=record["ID-Key"]
                    v_raw_ingest_start_time=record["raw_ingest_start_time"]
                    v_raw_folder_Name=record["raw_folder_Name"]
                    #print(v_raw_folder_Name)
                    
                    if v_raw_folder_Name == 'NO_DATA_TO_WRITE':
                        pass
                    else:
                        if not v_raw_folder_Name.startswith('s3://'):
                            v_raw_folder_Name='s3://'+v_raw_folder_Name
                        #print(v_raw_folder_Name)
                        try:
                            folders_dict_to_process[v_raw_folder_Name] += 1
                        except Exception:
                            folders_dict_to_process[v_raw_folder_Name] = 1
                
                v_distinct_paths_to_read=list(folders_dict_to_process.keys())
        
            logger.info("{app_name}: Consolidated all of the Paths i.e.v_distinct_paths_to_read:{v_distinct_paths_to_read}!!".format(app_name=app_name,v_distinct_paths_to_read=v_distinct_paths_to_read))
            
            ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
        
            ############################################################################################################################################################################################################  
        
            if v_distinct_paths_to_read == []:
                logger.info("{app_name}: NEW RAW DATA FILEs list is empty,so can process-log & exit : {v_distinct_paths_to_read}".format(app_name=app_name,v_distinct_paths_to_read=v_distinct_paths_to_read))
                v_output_path="NO_DATA_TO_WRITE"
                process_update_items['process_file_name']=v_output_path
                
            else:
                logger.info("{app_name}: Source data would be Fetched using s3 scan from : {v_distinct_paths_to_read}".format(app_name=app_name,v_distinct_paths_to_read=v_distinct_paths_to_read))
                
                current_ts=datetime.datetime.now()
                v_year,v_month,v_day=current_ts.year,current_ts.month,current_ts.day
                logger.info("{app_name}: v_year,v_month,v_day are [{v_year},{v_month},{v_day}]".format(app_name=app_name,v_year=v_year,v_month=v_month,v_day=v_day))        
                
                #try:
                df_new_incoming=spark.read.format("csv").option("header",True)\
                                                        .option("Inferschema",False)\
                                                        .option("delimiter",",")\
                                                        .load(v_distinct_paths_to_read)\
                                                        .select(*v_all_required_columns)\
                                                        .withColumn("input_file_name", input_file_name())
                
                logger.info("{app_name}: df_new_incoming.schema:{df_new_incoming_schema}".format(app_name=app_name,df_new_incoming_schema=df_new_incoming.schema)) 
                #df_new_incoming.show(100,False)
                process_update_items['src_file_name']=v_distinct_paths_to_read
                
                if v_always_overwrite:
                    logger.info("{app_name}: No Need to read the target data".format(app_name=app_name))
                    v_output_path="{}/{}/year=9999/month=12/day=31/".format(v_base_s3_output_path,v_ingestion_subject)
                    
                    process_update_items['process_file_name']=v_output_path+"*"
                    
                else:
                    ###################################### For Initial Load Exception is designed to catche ############################################
                    try:
                        #df_pre_existing=spark.read.format("csv").option("header",True)\
                        #                                        .option("Inferschema",False)\
                        #                                        .option("delimiter",",")\
                        #                                        .load(v_pre_existing_input_path)

                        df_pre_existing=spark.read.format("parquet").load(v_pre_existing_input_path) #.limit(0)
                                                                
                        logger.info("{app_name}: df_pre_existing.schema:{df_pre_existing_schema}".format(app_name=app_name,df_pre_existing_schema=df_pre_existing.schema)) 
                        
                        ##Column Addition Scenario considering extra columns in the incoming columns configuration##
                        v_new_incoming_added_columns = list(set(v_all_required_columns) - set(df_pre_existing.drop(*["GTN_CREATE_TS","input_file_name"]).columns))
                        logger.info("{app_name}: v_new_incoming_added_columns:{v_new_incoming_added_columns}".format(app_name=app_name,v_new_incoming_added_columns=v_new_incoming_added_columns)) 
                        
                        ##Column Deletion Scenario is not considered as of now##
                        
                        if v_new_incoming_added_columns == []:
                            logger.info("{app_name}: No New columns were added in the source incoming + metadata configuration,so going Normal way..!!".format(app_name=app_name))
                        else:
                            logger.info("{app_name}: New columns are added in the source incoming + metadata configuration,Hence doing column adjustments to support the framework to work..!!".format(app_name=app_name))
                            for new_col in v_new_incoming_added_columns:
                                df_pre_existing=df_pre_existing.withColumn(new_col,expr(""" CAST(NULL as string) """))
                            
                            logger.info("{app_name}: modified df_pre_existing schema: {df_pre_existing_schema} ".format(app_name=app_name,df_pre_existing_schema=df_pre_existing.schema))
                        df_pre_existing=df_pre_existing.select(*v_all_required_columns)
                        logger.info("{app_name}: Final df_pre_existing schema: {df_pre_existing_schema} ".format(app_name=app_name,df_pre_existing_schema=df_pre_existing.schema))
                    except Exception as e:
                        logger.warn("{app_name}: Target potentially Empty, seems to be Initial LOAD".format(app_name=app_name))
                        v_initial_load_flag=True
                    
                #####################################################################################################################################
                
                if not v_initial_load_flag and not v_always_overwrite:
                    logger.info("{app_name}: Target is Non-Empty,Seeems to be Non-Initial LOAD".format(app_name=app_name))
                    logger.info("{app_name}: df_pre_existing.schema:{df_pre_existing_schema} ".format(app_name=app_name,df_pre_existing_schema=df_pre_existing.schema))
                
                    df_new_incoming_with_hash=df_new_incoming.withColumn("NAT_KEY_HASH",sha2(concat_ws("",*(v_nat_key_cols)),256))\
                                                             .withColumn("ALL_KEY_HASH",sha2(concat_ws("",*(v_all_required_columns)),256))
                    #print("FULL df_new_incoming_with_hash dataset-------------->")
                    #df_new_incoming_with_hash.show(10,False)
                    
                    
                    df_pre_existing_with_hash=df_pre_existing.withColumn("NAT_KEY_HASH",sha2(concat_ws("",*(v_nat_key_cols)),256))\
                                                             .withColumn("ALL_KEY_HASH",sha2(concat_ws("",*(v_all_required_columns)),256))
                    #print("FULL df_pre_existing_with_hash dataset-------------->")
                    #df_pre_existing_with_hash.show(10,False)
                    
                    if v_source_dedup_enabled:
                        df_new_incoming_with_hash=df_new_incoming_with_hash\
                             .withColumn("RN_DEDUP",expr(""" ROW_NUMBER() OVER (PARTITION by NAT_KEY_HASH Order by {v_dedup_order_by_col_expr}) """.format(v_dedup_order_by_col_expr=v_dedup_order_by_col_expr)))\
                             .filter("RN_DEDUP=1")\
                             .drop("RN_DEDUP")
                    
                    logger.info("{app_name}: df_new_incoming_with_hash.schema:{df_new_incoming_with_hash_schema}".format(app_name=app_name,df_new_incoming_with_hash_schema=df_new_incoming_with_hash.schema))
                    
                    ##INTACT/Unchanged ones are left out i.e. only new inserts & existing Key based updates are considered
                    df_new_n_update_hashes = df_new_incoming_with_hash.select("ALL_KEY_HASH")\
                                                   .exceptAll(df_pre_existing_with_hash.select("ALL_KEY_HASH"))\
                                                   .withColumnRenamed("ALL_KEY_HASH","ALL_KEY_HASH_D")
                    
                    #print("FULL DIFF dataset(MASTER data to use))-------------->")
                    #df_new_n_update_hashes.show(50,False)
                    
                    df_new_n_update_hashes_tmp_brand_new = df_new_incoming_with_hash.select("NAT_KEY_HASH")\
                                                                 .exceptAll(df_pre_existing_with_hash.select("NAT_KEY_HASH"))\
                                                                 .withColumnRenamed("NAT_KEY_HASH","NAT_KEY_HASH_D")
                    #print("NATkey based DIFD dataset-------------->")
                    #df_new_n_update_hashes_tmp_brand_new.show(50,False)                    
                    #v_df_new_n_update_hashes_cnt=df_new_n_update_hashes.count()
                    logger.info("{app_name}: Differential dataset is figured out, taking differential count".format(app_name=app_name))
                    v_file_count=4 #int(v_df_new_n_update_hashes_cnt//v_per_file_max_record +1)
                    logger.info("{app_name}: v_file_count={v_file_count}".format(app_name=app_name,v_file_count=v_file_count))
                    df_new_n_update_hashes.repartition(v_file_count).write.mode("overwrite").parquet(v_temp_output_path)
                    df_new_n_update_hashes=spark.read.parquet(v_temp_output_path)    
                    logger.info("{app_name}: df_new_n_update_hashes.schema:{df_new_n_update_hashes_schema}".format(app_name=app_name,df_new_n_update_hashes_schema=df_new_n_update_hashes.schema))
                    #print("I/U DIFF dataset with DML_IND-------------->")
                    #df_new_n_update_hashes.show(50,False)
                    
                    v_df_new_n_update_hashes_cnt=df_new_n_update_hashes.count()
                    logger.info("{app_name}: v_df_new_n_update_hashes_cnt={v_df_new_n_update_hashes_cnt}".format(app_name=app_name,v_df_new_n_update_hashes_cnt=v_df_new_n_update_hashes_cnt))
                    
                    #df_differential_incoming = df_new_incoming_with_hash.alias("T1").join(df_new_n_update_hashes.alias("T2"),[col("T1.NAT_KEY_HASH") == col("T2.NAT_KEY_HASH_D")],'inner')
                    df_differential_incoming = df_new_incoming_with_hash.join(df_new_n_update_hashes,[ df_new_incoming_with_hash.ALL_KEY_HASH ==  df_new_n_update_hashes.ALL_KEY_HASH_D ],'inner')\
                                                                        .join(df_new_n_update_hashes_tmp_brand_new, [ df_new_incoming_with_hash.NAT_KEY_HASH ==  df_new_n_update_hashes_tmp_brand_new.NAT_KEY_HASH_D ],'left')\
                                                                        .withColumn("DML_IND",expr(""" CASE WHEN NAT_KEY_HASH_D IS NOT NULL THEN 'I' ELSE 'U' END """))\
                                                                        .drop(*["NAT_KEY_HASH","ALL_KEY_HASH","NAT_KEY_HASH_D","ALL_KEY_HASH_D"])
                    
                    logger.info("{app_name}: df_differential_incoming.schema:{df_differential_incoming_schema}".format(app_name=app_name,df_differential_incoming_schema=df_differential_incoming.schema))
                    #print("Final df_differential_incoming with DML_IND-------------->")
                    #df_differential_incoming.show(50,False)
                else:
                    logger.info("{app_name}: seems to be Initial LOAD, hence the incoming full dataset will be taken to the Target path".format(app_name=app_name))
                    df_differential_incoming=df_new_incoming.withColumn("DML_IND",expr(""" 'I' """))
                    
                
                v_df_differential_incoming_count=df_differential_incoming.count()
                logger.info("{app_name}: v_df_differential_incoming_count={v_df_differential_incoming_count}".format(app_name=app_name,v_df_differential_incoming_count=v_df_differential_incoming_count))
                df_read_s3_cnt=v_df_differential_incoming_count

                
                if v_df_differential_incoming_count >0:
                    logger.info("{app_name}: FINAL Diff dataset is being written back into:{v_output_path}".format(app_name=app_name,v_output_path=v_output_path))
                    
                    if v_datawrite_partition_dict == {} or v_datawrite_partition_dict =="" :
                        v_repartition_count=int(v_df_differential_incoming_count//v_per_file_max_record +1)
                        logger.info("{app_name}: Diff. Data wrinting Non-partitioned way ..!!".format(app_name=app_name))
                        df_differential_incoming.withColumn("GTN_CREATE_TS",expr(""" current_timestamp() """))\
                                                .repartition(v_repartition_count)\
                                                .write\
                                                .mode(v_spark_write_mode)\
                                                .parquet(v_output_path)
                    else:
                        logger.info("{app_name}: Diff. Data wrinting Partitioned way ..!! partition_col: {v_datawrite_partition_column}".format(app_name=app_name,v_datawrite_partition_column=v_datawrite_partition_column))
                        v_repartition_count=4
                        if v_datawrite_partition_column not in df_differential_incoming.columns:
                            df_differential_incoming=df_differential_incoming.withColumn(v_datawrite_partition_column,expr(""" {} """.format(v_datawrite_partition_expr)))
                        df_differential_incoming.withColumn("GTN_CREATE_TS",expr(""" current_timestamp() """))\
                                                .repartition(v_repartition_count)\
                                                .write\
                                                .mode(v_spark_write_mode)\
                                                .partitionBy(v_datawrite_partition_column)\
                                                .parquet(v_output_path)
                                            
                    logger.info("{app_name}: FINAL diff data write completed".format(app_name=app_name))
                    process_update_items['process_file_name']=v_output_path+"*"

                else:
                    logger.info("{app_name}: ZERO Differential count, Hence nothing was written..!!".format(app_name=app_name))
                    v_output_path="NO_DATA_TO_WRITE"
                    process_update_items['process_file_name']=v_output_path
                    
    except Exception as e:
        v_error=str(e)
        v_output_path=""
        df_read_s3_cnt=0
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name,v_error=v_error))
        
    ############################################### POST-PROCESS LOGGING ACTIVITY STARTS #######################################################
    if v_error != "":
        if len(v_error) > 500:
            try:
                logger.error("{app_name}: Since ERROR string is more than 500 characters,Trying to parse the error, error:{e}".format(app_name=app_name,e=e1))
                v_error_short= v_error.split("Caused by:")[1].split("at ")[0]
            except Exception as e1:
                logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name,e=e1))
                try:
                    v_error_short= v_error.split("Trace:")[1].split("Exception:")[1]
                except Exception as e2:
                    logger.error("{app_name}: Unable to parse the error, error:{e}".format(app_name=app_name,e=e1))
                    v_error_short=v_error[:500]
        else:
            v_error_short=v_error
    else:
        v_error_short=v_error
    
    v_process_folder_name=v_output_path
    v_process_data_count=df_read_s3_cnt
    
    for i in range(0,fetched_records_count):
        if v_raw_file_ingestion_automated == 'Not_Yet':
            logger.info("{app_name}: KEY & Sort key obtained differently for this case".format(app_name=app_name))
        else:
            record=records[i]
            v_key_val=record["ID-Key"]
            v_raw_ingest_start_time=record["raw_ingest_start_time"]
        
        update_info_dict={'ID-Key':v_key_val,'raw_ingest_start_time':v_raw_ingest_start_time,'glue_process_job_id':job_id,'glue_process_job_run_id':job_run_id,'process_folder_name': v_process_folder_name,'process_error':v_error_short,'process_data_count':v_process_data_count,'process_start_time':v_process_start_time}
        response_code,attribute_changed_value = utility_modules.process_log_updation(update_info_dict,v_end_zone)
        logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name,response_code=response_code,attribute_changed_value=attribute_changed_value))
    
    if v_error != "":
        utility_modules.message_content(process_update_items, v_error, v_layer_type,v_env)
        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,v_error=v_error))
        
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))
    job.commit()
