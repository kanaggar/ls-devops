import sys
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.sql import SparkSession
from pyspark.sql.types import StructType, StructField, IntegerType ,LongType
from pyspark.sql.functions import sha2,concat_ws,expr,lit,col,broadcast
import datetime
import utility_modules

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME'])

v_config_key='modeln-mco_report_build-rds_load'


def prepare_all_individual_data_views():
    spark.conf.set("spark.sql.autoBroadcastJoinThreshold",104857600)
    for v_table in v_source_tables_columns_dict:
        print("Starting view creation for :{}".format(v_table))
        v_table=v_table.upper()
        v_required_columns_list=[col.lstrip().rstrip() for col in v_source_tables_columns_dict[v_table].split(",")]
        v_input_data_path="{}/modeln/{}/".format(v_base_s3_output_path,v_table)
        v_spark_temp_view_name="{}_view".format(v_table)

        if v_input_data_format == 'csv':
            df_read=spark.read.option("header",True).option("inferschema",False).option("delimiter",",").csv(v_input_data_path).select(*v_required_columns_list)
        elif v_input_data_format == 'parquet':
            df_read=spark.read.parquet(v_input_data_path).select(*v_required_columns_list)
        else:
            raise ValueError("prepare_all_individual_data_views: input file format Not Supported Yet..!!")
            
        if v_table in ['ADJITEM']:
            #.filter(expr(""" {} """.format(v_adjitem_filter_expr)))\
            df_read_adjitem=df_read\
                   .withColumn("RN_DEDUP",expr(""" ROW_NUMBER() OVER (PARTITION by {v_nat_keys} Order by {v_dedup_order_by_col_expr}) """.format(v_nat_keys=v_nat_keys,v_dedup_order_by_col_expr=v_dedup_order_by_col_expr)))\
                   .filter("RN_DEDUP=1")\
                   .drop("RN_DEDUP")
            print("df_read_adjitem.rdd.getNumPartitions()=",df_read_adjitem.rdd.getNumPartitions())
            #df_read_adjitem.repartition(50)
                   
            df_read_adjitem.createOrReplaceTempView(v_spark_temp_view_name)
        else:
            df_read=df_read.dropDuplicates()
            if v_table not in ['ADJITEM','SUBMITEM']:
                df_read=broadcast(df_read)
                #df_read.cache()
            else:
                print("ELSE: df_read.rdd.getNumPartitions()=",df_read.rdd.getNumPartitions())
            df_read.createOrReplaceTempView(v_spark_temp_view_name)
        print("view created: {}".format(v_spark_temp_view_name))
        


###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
output_data_count=0
v_key_val,v_raw_ingest_start_time,v_zone,app_name,v_target_table_name,v_rds_start_time,job_id,job_run_id,v_end_zone="NA","NA","NA","NA","NA","NA","NA","NA","NA"
v_error = ""
v_layer_type = "RDS_LOAD"
rds_update_items = {'id_key': v_config_key, 'glue_rds_job_id': v_config_key, 'glue_rds_job_run_id': 'NA','app_name': 'NA',
                    'glue_wf_name': 'NA','input_data_path': 'NA', 'rds_schema': 'NA', 'target_table_name': 'NA'}

############################################################################################################################################
spark = SparkSession.builder.appName(app_name).getOrCreate()
glueContext = GlueContext(spark)
logger = glueContext.get_logger()


try:
    v_env=args['ENV'].lower().strip()
    print("v_env=",v_env)
    AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV,APP = utility_modules.get_aws_paramteres(v_env)
    
    response = utility_modules.scan_dynamo_config_by_key(v_config_key)
    response_code=response['ResponseMetadata']['HTTPStatusCode']
    if response_code != 200:
        raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))
    
    config_records=response['Items']
    if len(config_records) != 1:
        raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))
        
    config_record=config_records[0]
    app_name = config_record["app_name"]
    
    try: v_glue_wf_name = config_record['glue_wf_name'].format(APP=APP)
    except Exception: v_glue_wf_name="NA"
    
    v_rds_schema=config_record["rds_schema"]
    v_target_table_name = config_record["target_table_name"]
    
    job_id = args['JOB_NAME']
    logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name,job_id=job_id))
    job_run_id = args['JOB_RUN_ID']
    logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name,job_run_id=job_run_id))
    
    rds_update_items['glue_rds_job_id']= job_id
    rds_update_items['glue_rds_job_run_id']= job_run_id
    rds_update_items['app_name']= app_name
    rds_update_items['glue_wf_name']= v_glue_wf_name
    rds_update_items['rds_schema']= v_rds_schema
    rds_update_items['target_table_name']= v_target_table_name
        
        
    secret_name = config_record["secret_name"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
    region_name = config_record["secret_region_name"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
    v_data_source= config_record["source"]
    v_ingestion_subject = config_record["ingestion_subject"]
    v_zone = config_record["processing_zone"]
    
    v_starting_zone=v_zone
    if v_starting_zone.lower() == 'rds_start':
        v_end_zone='rds_end'
    elif v_starting_zone.lower() == 'process_start':
        v_end_zone='process_end'
    else:
        v_end_zone=v_zone
            
    v_dedup_order_by_col_expr = config_record["dedup_order_by_col_expr"]
    v_base_s3_output_path = config_record["base_s3_output_path"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
    v_nat_keys = config_record["nat_keys"]
    v_query = config_record["query"] 
    v_rds_schema_cols = [col for col in v_rds_schema.split(",")]
    v_incremental_fetch_expr=config_record["incremental_fetch_expr"]
    v_input_data_format=config_record["input_data_format"].lower().lstrip().rstrip()
    v_datawrite_partition_dict=config_record["datawrite_partition_dict"]
    
    if v_datawrite_partition_dict == {} or v_datawrite_partition_dict =="" :
        print("Partitioned write is disabled..!! for app_name={}".format(app_name))
        v_datawrite_partition_column=""
    else:
        print("Partitioned write is Enabled..!! for app_name={}".format(app_name))
        v_datawrite_partition_column = v_datawrite_partition_dict["DATAWRITE_PARTITION_COLUMN"] #"Period_Submitted_year"
        v_datawrite_partition_expr = v_datawrite_partition_dict["DATAWRITE_PARTITION_EXPR"]  #"substr(CAST(`Period Submitted` as string),1,4)"
    
    if config_record["spark_write_mode"] == "":
        v_spark_write_mode="append"
    else:
        v_spark_write_mode=config_record["spark_write_mode"]
    
    if config_record["files_output_count"] == "":
        v_files_output_count=1
    else:
        v_files_output_count=int(config_record["files_output_count"])
    
    current_ts = datetime.datetime.now()
    print(current_ts)
    
    if v_incremental_fetch_expr != "":
        variables_dict=utility_modules.get_incremental_fetch_variables(v_config_key,v_incremental_fetch_expr)
        try: v_start_range_fy = variables_dict['v_start_range_fy']
        except Exception: v_start_range_fy=""
        
        try: v_end_range_fy = variables_dict['v_end_range_fy']
        except Exception: v_end_range_fy=""
        
        try: v_start_range_month = variables_dict['v_start_range_month']
        except Exception: v_start_range_month=""
        
        try: v_end_range_month = variables_dict['v_end_range_month']
        except Exception: v_end_range_month=""
        
        try: v_start_ADJITM_DT_START = variables_dict['v_start_ADJITM_DT_START']
        except Exception: v_start_ADJITM_DT_START=""
        
        try: v_end_ADJITM_DT_START = variables_dict['v_end_ADJITM_DT_START']
        except Exception: v_end_ADJITM_DT_START=""
        
        print(v_start_range_fy,v_end_range_fy)
        print(v_start_range_month,v_end_range_month)
        print(v_start_ADJITM_DT_START,v_end_ADJITM_DT_START)
        
        print("{app_name}: Starting for v_start_range_fy={v_start_range_fy} & v_end_range_fy={v_end_range_fy} & v_start_range_month={v_start_range_month} & v_end_range_month={v_end_range_month} & v_start_ADJITM_DT_START={v_start_ADJITM_DT_START} & v_end_ADJITM_DT_START={v_end_ADJITM_DT_START}".format(app_name=app_name,v_start_range_fy=v_start_range_fy,v_end_range_fy=v_end_range_fy,v_start_range_month=v_start_range_month,v_end_range_month=v_end_range_month,v_start_ADJITM_DT_START=v_start_ADJITM_DT_START,v_end_ADJITM_DT_START=v_end_ADJITM_DT_START))
    
        v_start_dt_range=str(v_start_ADJITM_DT_START)
        print("v_start_dt_range=",v_start_dt_range)
        v_start_dt_range_mod=v_start_dt_range.replace('-','')[0:6]
        print("v_start_dt_range_mod=",v_start_dt_range_mod)
        v_adjitem_filter_expr="ADJITM_DT_END_MONTH>={}".format(v_start_dt_range_mod)
        print("v_adjitem_filter_expr=",v_adjitem_filter_expr)
        
        query_final=v_query.format(v_start_range_fy=v_start_range_fy,v_end_range_fy=v_end_range_fy,v_start_range_month=v_start_range_month,v_end_range_month=v_end_range_month,v_start_ADJITM_DT_START=v_start_ADJITM_DT_START,v_end_ADJITM_DT_START=v_end_ADJITM_DT_START,v_start_dt_range=v_start_dt_range)
    else:
        query_final=v_query
    
    #print("2. query_final=",query_final)
    
    spark = SparkSession.builder.appName(app_name).getOrCreate()
    glueContext = GlueContext(spark)
    logger = glueContext.get_logger()
    job = Job(glueContext)
    job.init(args['JOB_NAME'], args)
    logger.info("{app_name}: Master Job starting..for config-Key: {v_config_key} ".format(app_name=app_name,v_config_key=v_config_key))
    logger.info("{app_name}: v_args:{v_args}".format(app_name=app_name,v_args=args))
    
    try: 
        v_special_datatype_casting_dict = config_record["special_datatype_casting_dict"]
        if v_special_datatype_casting_dict== "":
            v_special_datatype_casting_dict={}
    except Exception: 
        v_special_datatype_casting_dict={}
        
    try: 
        v_source_tables_columns_dict = config_record["source_tables_columns_dict"]
        if v_source_tables_columns_dict== "":
            v_source_tables_columns_dict={}
    except Exception: 
        v_source_tables_columns_dict={}
    
    try: 
        v_columns_mapping_dict = config_record["columns_mapping_dict"]
        if v_columns_mapping_dict== "":
            v_columns_mapping_dict={}
    except Exception: 
        v_columns_mapping_dict={}
    
    ############################################### PRE-PROCESS LOGGING ACTIVITY STARTS #######################################################
    ######################################################################################################
    
    current_ts = datetime.datetime.now()
    v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day
    current_ts_formatted=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    print("current_ts_formatted=",current_ts_formatted)
    current_ts_formatted2=str(current_ts.strftime('%Y%m%d%H%M%S'))
    print("current_ts_formatted2=",current_ts_formatted2)
    logger.info("{app_name}: v_year,v_month,v_day are [{v_year},{v_month},{v_day}]".format(app_name=app_name, v_year=v_year,v_month=v_month, v_day=v_day))
    
    ######################################################################################################
    
    v_key_val="{}-{}-{}".format(v_data_source,v_ingestion_subject.lower(),current_ts_formatted2)
    logger.info("{app_name}: v_key_val=[{v_key_val}]".format(app_name=app_name, v_key_val=v_key_val))                                                                                    
    
    params_dict={'data_source': v_data_source,'ingestion_subject': v_ingestion_subject.lower(),'job_id': job_id,'job_run_id': job_run_id}
    
    metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(params_dict)
    logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(app_name=app_name,metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))
    
    response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
    #print("2: ",response_code)
    logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,response_code=response_code))
    
    ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
    v_rds_start_time = ""
    v_output_path="{}/{}/{}/year={}/month={}/day={}/".format(v_base_s3_output_path,v_data_source,v_ingestion_subject,v_year,v_month,v_day)
    logger.info("{app_name}: S3 v_output_path: {v_output_path}".format(app_name=app_name,v_output_path=v_output_path))
    
    #######################################################################################################
    
    logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))
    username,password,url,driver_class=utility_modules.get_secret(secret_name,region_name)
    logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))
    
    ######################################################################################################
    logger.info("{app_name}: Source data would be Fetched using Query: {query_final}".format(app_name=app_name,query_final=query_final))


    logger.info("{app_name}: ALL Views are starting to get created into Memory".format(app_name=app_name))
    prepare_all_individual_data_views()
    logger.info("{app_name}: ALL Views got created in Memory".format(app_name=app_name))
    mco_report_df=spark.sql(query_final) #v_mco_report_sql)
    logger.info("{app_name}: POST Raw Report Query execution: mco_report_df.schema={v_schema}".format(app_name=app_name,v_schema=mco_report_df.schema))
    #print("mco_report_df.rdd.getNumPartitions()=",mco_report_df.rdd.getNumPartitions())
    
    if v_special_datatype_casting_dict != {}:
        logger.info("{app_name}: Starting Special dataType casting as per the input Configuration: v_special_datatype_casting_dict={v_special_datatype_casting_dict}".format(app_name=app_name,v_special_datatype_casting_dict=v_special_datatype_casting_dict))
        for e in v_special_datatype_casting_dict.keys():
            v_casted_expr="cast(`"+e+"` as "+v_special_datatype_casting_dict[e]+")"
            mco_report_df=mco_report_df.withColumn("{}".format(e),expr(""" {} """.format(v_casted_expr)))
            
        logger.info("{app_name}: POST DATATYPE Modifications: mco_report_df.schema={v_schema}".format(app_name=app_name,v_schema=mco_report_df.schema))  
     
    logger.info("{app_name}: Starting data write onto S3: {v_output_path} ".format(app_name=app_name,v_output_path=v_output_path))
    
    mco_report_df.repartition(v_files_output_count)\
                 .write\
                 .mode("overwrite")\
                 .parquet(v_output_path)
                 
    logger.info("{app_name}: Ending data write onto RDS: {v_output_path} ".format(app_name=app_name,v_output_path=v_output_path))
    
    rds_update_items['input_data_path']= v_output_path+"*"
    
    mco_report_df=spark.read.parquet(v_output_path)
    logger.info("{app_name}: POST Parquet data READ from S3 : mco_report_df.schema={v_schema}".format(app_name=app_name,v_schema=mco_report_df.schema))
    mco_report_df_cnt=mco_report_df.count()
    logger.info("{app_name}: POST Parquet data READ from S3 : mco_report_df_cnt={mco_report_df_cnt}".format(app_name=app_name,mco_report_df_cnt=mco_report_df_cnt))
    
    mco_report_df.show(10,False)
    
    
    if v_columns_mapping_dict != {}:
        logger.info("{app_name}: Columns getting remapped to new naming convension : {v_columns_mapping_dict} ".format(app_name=app_name,v_columns_mapping_dict=v_columns_mapping_dict))
        v_mco_old_cols_list=[e for e in v_columns_mapping_dict]
        v_mco_new_cols_list=[e for e in v_columns_mapping_dict.values()]
        
        mco_report_df_mod=mco_report_df.select(*v_mco_old_cols_list).toDF(*v_mco_new_cols_list).select(*v_rds_schema_cols)

        logger.info("{app_name}: Columns got remapped to new naming convension : mco_report_df_mod.schema={v_schema}".format(app_name=app_name,v_schema=mco_report_df_mod.schema))
        mco_report_df_mod.show(10,False)
    else:
        mco_report_df_mod=mco_report_df
    
    current_ts = datetime.datetime.now()
    v_rds_start_time = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    #print("v_rds_start_time=",v_rds_start_time)
    logger.info("{app_name}: RDS Data insertion is Starting at v_rds_start_time={v_rds_start_time} onto v_target_table_name={v_target_table_name}".format(app_name=app_name,v_rds_start_time=v_rds_start_time,v_target_table_name=v_target_table_name))

    mco_report_df_mod.withColumn("GTN_CREATE_TS",expr(""" current_timestamp() """))\
                     .write\
                     .format("jdbc")\
                     .mode(v_spark_write_mode)\
                     .option("url",url)\
                     .option("driver",driver_class)\
                     .option("dbtable",v_target_table_name)\
                     .option("user",username)\
                     .option("password",password)\
                     .option("numPartitions",40)\
                     .save()
    
    logger.info("{app_name}: Ending RDS write at: {v_target_table_name}".format(app_name=app_name,v_target_table_name=v_target_table_name))
    output_data_count=mco_report_df_cnt
    
except Exception as e:
    v_error=str(e)
    v_output_path=""
    logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name,v_error=v_error))
    #print("process_log_updation: ERROR Captured during actual data Update:{}".format(e))
    #raise e 


############################################### POST-PROCESS LOGGING ACTIVITY STARTS #######################################################
if v_error != "":
    if len(v_error) > 500:
        output_data_count=0
        try:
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
    

#print("v_error_short:",v_error_short)
update_info_dict={'ID-Key':v_key_val,'raw_ingest_start_time':v_raw_ingest_start_time,'rds_target_table': v_target_table_name,'rds_error':v_error_short,'rds_data_count':output_data_count ,'rds_start_time':v_rds_start_time,'glue_rds_job_id': job_id, 'glue_rds_job_run_id':job_run_id}

response_code,attribute_changed_value = utility_modules.process_log_updation(update_info_dict,v_end_zone)
logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name,response_code=response_code,attribute_changed_value=attribute_changed_value))

if v_error != "":
    utility_modules.message_content(rds_update_items, v_error, v_layer_type,v_env)
    raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,v_error=v_error))
############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
logger.info("{app_name}: Master Job Ending..for config-Key:{v_config_key}!!".format(app_name=app_name,v_config_key=v_config_key))
job.commit()
