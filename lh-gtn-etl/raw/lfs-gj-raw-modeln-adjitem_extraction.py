import sys
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.sql import SparkSession
from pyspark.sql.types import StructType, StructField, IntegerType ,LongType
from pyspark.sql.functions import col, expr
import boto3
import json
from botocore.exceptions import ClientError
import datetime
import utility_modules

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME'])


def data_fetch(v_config_key):

    ###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
    output_data_count=0
    v_key_val,v_raw_ingest_start_time,v_zone,app_name="NA","NA","NA","NA"
    v_error = ""
    v_layer_type = "DB_RAW"
    raw_update_items = {'id_key': v_config_key, 'glue_ingest_job_id': v_config_key, 'glue_ingest_job_run_id': 'NA','app_name': 'NA',
                        'glue_wf_name': 'NA','raw_ingestion_output_path': 'NA','incremental_fetch_expr': 'NA','current_query_being_run': 'NA'}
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
        secret_name = config_record["secret_name"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        region_name = config_record["secret_region_name"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        v_data_source= config_record["source"]
        v_ingestion_subject = config_record["ingestion_subject"]
        v_zone = config_record["processing_zone"]
        v_base_s3_output_path = config_record["base_s3_output_path"].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
        v_special_datatype_casting_dict = config_record["special_datatype_casting_dict"]
        v_query = config_record["query"] 
        v_csv_schema = config_record["csv_schema"]
        v_expected_src_schema = config_record["expected_src_schema"]
        v_incremental_fetch_expr=config_record["incremental_fetch_expr"]
        v_datawrite_partition_dict=config_record["datawrite_partition_dict"]
        v_chunk_wise_fetch_needed=True if config_record["chunk_wise_fetch_needed"].upper() == 'TRUE' else False
        
        try: v_glue_wf_name = config_record['glue_wf_name'].format(APP=APP)
        except Exception: v_glue_wf_name="NA"
        
        raw_update_items['app_name']=app_name
        raw_update_items['glue_wf_name']=v_glue_wf_name
        raw_update_items['incremental_fetch_expr']=v_incremental_fetch_expr
        
        quantity=int(v_incremental_fetch_expr.split("_")[0])
        unit=v_incremental_fetch_expr.split("_")[1]
        print(quantity,unit) 
        if unit.upper() != 'MONTHS':
            raise ValueError("{app_name}: unit should be MONTHS ..!!! but is configured as: {unit}".format(app_name=app_name,unit=unit))
        
        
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
            
            #print(v_start_range_fy,v_end_range_fy)
            #print(v_start_range_month,v_end_range_month)
            #print(v_start_ADJITM_DT_START,v_end_ADJITM_DT_START)
            print("{app_name}: Starting for v_start_range_fy={v_start_range_fy} & v_end_range_fy={v_end_range_fy} & v_start_range_month={v_start_range_month} & v_end_range_month={v_end_range_month} & v_start_ADJITM_DT_START={v_start_ADJITM_DT_START} & v_end_ADJITM_DT_START={v_end_ADJITM_DT_START}".format(app_name=app_name,v_start_range_fy=v_start_range_fy,v_end_range_fy=v_end_range_fy,v_start_range_month=v_start_range_month,v_end_range_month=v_end_range_month,v_start_ADJITM_DT_START=v_start_ADJITM_DT_START,v_end_ADJITM_DT_START=v_end_ADJITM_DT_START))
            
            #v_start,v_end=v_start_ADJITM_DT_START,v_end_ADJITM_DT_START
            #query_final=v_query.format(v_start=v_start,v_end=v_end)
        else:
            query_final=v_query
        
        
        spark = SparkSession.builder.appName(app_name).getOrCreate()
        glueContext = GlueContext(spark)
        logger = glueContext.get_logger()
        ## @params: [JOB_NAME]
        args = getResolvedOptions(sys.argv, ['JOB_NAME'])
        job = Job(glueContext)
        job.init(args['JOB_NAME'], args)
        logger.info("{app_name}: Master Job starting..!!".format(app_name=app_name))
        
        #print(v_start_ADJITM_DT_START,v_end_ADJITM_DT_START)
        logger.info("{app_name}: STARTING VALUES to be used: {v_start_ADJITM_DT_START} & {v_end_ADJITM_DT_START}".format(app_name=app_name,v_start_ADJITM_DT_START=v_start_ADJITM_DT_START,v_end_ADJITM_DT_START=v_end_ADJITM_DT_START))
        
        
        ############################################### PRE-PROCESS LOGGING ACTIVITY STARTS #######################################################
        
        job_id = args['JOB_NAME']
        logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name,job_id=job_id))
        job_run_id = args['JOB_RUN_ID']
        logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name,job_run_id=job_run_id))
        
        raw_update_items['glue_ingest_job_id']=job_id
        raw_update_items['glue_ingest_job_run_id']=job_run_id
        
        ######################################################################################################
        
        current_ts = datetime.datetime.now()
        v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day
        current_ts_formatted=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        print("current_ts_formatted=",current_ts_formatted)
        current_ts_formatted2=str(current_ts.strftime('%Y%m%d%H%M%S'))
        print("current_ts_formatted2=",current_ts_formatted2)
        logger.info("{app_name}: v_year,v_month,v_day are [{v_year},{v_month},{v_day}]".format(app_name=app_name, v_year=v_year,v_month=v_month, v_day=v_day))
        
        ######################################################################################################
        ######################################################################################################
        
        v_key_val="{}-{}-{}".format(v_data_source.lower(),v_ingestion_subject.lower(),current_ts_formatted2)
        logger.info("{app_name}: v_key_val=[{v_key_val}]".format(app_name=app_name, v_key_val=v_key_val))                                                                                    
        
        params_dict={'data_source': v_data_source.lower(),'ingestion_subject': v_ingestion_subject.lower(),'job_id': job_id,'job_run_id': job_run_id}
        
        metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time = utility_modules.process_metadata_dict_formation(params_dict)
        #print("1: ",metadata_initial_insert_dict_formed,v_key_val,v_raw_ingest_start_time)
        logger.info("{app_name}:  metadata_initial_insert_dict_formed: {metadata_initial_insert_dict_formed} ".format(app_name=app_name,metadata_initial_insert_dict_formed=metadata_initial_insert_dict_formed))
        
        response_code = utility_modules.process_log_insertion(metadata_initial_insert_dict_formed)
        #print("2: ",response_code)
        logger.info("{app_name}: process_log_insertion response_code: {response_code} ".format(app_name=app_name,response_code=response_code))
        
        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
        #v_output_path="s3://lfs-lh-dev-raw-us-east-1-711121657991/{}/{}/year={}/month={}/day={}/".format(v_data_source.lower(),v_ingestion_subject,v_year,v_month,v_day)
        v_output_path="{}/{}/{}/year={}/month={}/day={}/".format(v_base_s3_output_path,v_data_source.lower(),v_ingestion_subject,v_year,v_month,v_day)
        logger.info("{app_name}: S3 v_output_path: {v_output_path}".format(app_name=app_name,v_output_path=v_output_path))
        
        
        logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))
        username,password,url,driver_class=utility_modules.get_secret(secret_name,region_name)
        logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))
        
        #########################################################################################################
        
        #v_start_ADJITM_DT_START,v_end_ADJITM_DT_START='2019-01-01','2021-12-31'
        #quantity=35
        
        logger.info("{app_name}: OVERRIDDING VALUES to be used: {v_start_ADJITM_DT_START} & {v_end_ADJITM_DT_START}".format(app_name=app_name,v_start_ADJITM_DT_START=v_start_ADJITM_DT_START,v_end_ADJITM_DT_START=v_end_ADJITM_DT_START))
    
    
        if v_chunk_wise_fetch_needed:
            v_start=str(v_start_ADJITM_DT_START)[:8]+'01'
            year_portion,next_month = utility_modules.get_next_month(str(v_start_ADJITM_DT_START)[:4],str(v_start_ADJITM_DT_START)[5:7])
            print(year_portion , next_month)
            v_end=str(year_portion) +'-'+ str(next_month) +'-01'
        else:
            v_start,v_end=v_start_ADJITM_DT_START,v_end_ADJITM_DT_START
            quantity=0
            
            
        #v_start,v_end='2023-04-01','2023-05-01'
        print("v_start,v_end :",v_start,v_end)
        
        total_test_check_data_count=0
        
        #for i in range(0,1):
        for i in range(0,quantity+1):
            print(i)
            if i==0:
                print("v_start , v_end to be used as is")
            else:
                year_portion,next_month= utility_modules.get_next_month(str(v_start)[:4],str(v_start)[5:7])
                print(year_portion , next_month)
                #v_start=str(v_start)[:8]+'01'
                v_end=str(year_portion) +'-'+ str(next_month) +'-01'
            print("VALUES to be used:",v_start , v_end)
            logger.info("{app_name}: VALUES to be used: {v_start} & {v_end}".format(app_name=app_name,v_start=v_start,v_end=v_end))
            
            #v_start='2019-01-01'
            #v_end='2019-02-01'
            #v_where_condition_expr="WHERE ADJITM_DT_END>=to_date('{v_start}','YYYY-MM-DD') AND ADJITM_DT_END < to_date('{v_end}','YYYY-MM-DD') ".format(v_start=v_start,v_end=v_end)
            #query=f""" {v_query} """
            query_final=v_query.format(v_start=v_start,v_end=v_end)
            #print("query_final:",query_final)
            v_start_month_year=v_start[:7].replace('-','')
            logger.info("{app_name}: VALUES to be used: v_start_month_year={v_start_month_year}".format(app_name=app_name,v_start_month_year=v_start_month_year))
            #########################################################################################################
            
            raw_update_items['current_query_being_run']=query_final
            
            logger.info("{app_name}: Starting Source data PRE_Fetch query_final={query_final}".format(app_name=app_name,query_final=query_final))
            df_source_db_read = spark.read\
            .format("jdbc")\
            .option("url",url )\
            .option("driver",driver_class)\
            .option("dbtable",query_final)\
            .option("user",username)\
            .option("password",password)\
            .load()
            
            logger.info("{app_name}: Ending DF formation Source data-fetch DF formation initiation".format(app_name=app_name))
            logger.info("{app_name}: Checking data count".format(app_name=app_name))
            df_source_db_read_count_checker=df_source_db_read.limit(2).count()
            logger.info("{app_name}: df_source_db_read_count_checker={df_source_db_read_count_checker}".format(app_name=app_name,df_source_db_read_count_checker=df_source_db_read_count_checker))
            
            total_test_check_data_count +=df_source_db_read_count_checker
            
            if df_source_db_read_count_checker > 0:
                logger.info("{app_name}: df_source_db_read does have suitable data to write Starting to write".format(app_name=app_name))
                v_output_path_sub="{}iteration={}".format(v_output_path,i)
                
                if v_datawrite_partition_dict != {}:
                    df_source_db_read=df_source_db_read.withColumn(v_datawrite_partition_column,expr(""" {} """.format(v_datawrite_partition_expr)))
                    
                    logger.info("{app_name}: Starting PRE_Fetch S3 write WITH CONFIGURED PARTITIONING at: {v_output_path_sub}".format(app_name=app_name,v_output_path_sub=v_output_path_sub))
                    
                    df_source_db_read.repartition(v_files_output_count)\
                                  .write.format("csv")\
                                  .option("header",True).option("delimiter",",")\
                                  .mode(v_spark_write_mode)\
                                  .option("nullValue", "")\
                                  .option("treatEmptyValuesAsNulls","true")\
                                  .partitionBy(v_datawrite_partition_column)\
                                  .save(v_output_path_sub)
                                  
                else:
                    logger.info("{app_name}: Starting PRE_Fetch S3 write WITHOUT ANY PARTITIONING at: {v_output_path_sub}".format(app_name=app_name,v_output_path_sub=v_output_path_sub))
                    df_source_db_read.repartition(v_files_output_count)\
                                  .write.format("csv")\
                                  .option("header",True).option("delimiter",",")\
                                  .mode(v_spark_write_mode)\
                                  .option("nullValue", "")\
                                  .option("treatEmptyValuesAsNulls","true")\
                                  .save(v_output_path_sub)
                                  
                logger.info("{app_name}: Ending PRE_Fetch S3 write at: {v_output_path_sub}".format(app_name=app_name,v_output_path_sub=v_output_path_sub))
            else:
                logger.info("{app_name}: df_source_db_read does not have any suitable data to write hence not writing anything".format(app_name=app_name))
            v_start=v_end


        logger.info("{app_name}: TOTAL total_test_check_data_count= {total_test_check_data_count}".format(app_name=app_name,total_test_check_data_count=total_test_check_data_count))
        
        if total_test_check_data_count > 0:
            raw_update_items['raw_ingestion_output_path']=v_output_path +"*"        
            output_data_count=spark.read.option("header",True).csv(v_output_path).count()
        else:
            output_data_count=0
            v_output_path="NO_DATA_TO_WRITE"
        
        logger.info("{app_name}: TOTAL S3 write records count= {output_data_count}".format(app_name=app_name,output_data_count=output_data_count))
            
    except Exception as e:
        v_error=str(e)
        v_output_path=""
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name,v_error=v_error))
        #print("process_log_updation: ERROR Captured during actual data Update:{}".format(e))
        #raise e 
        
    ############################################### POST-PROCESS LOGGING ACTIVITY STARTS #######################################################
    if v_error == "":
        logger.info("{app_name}: Functional Part of the Process Finished clean..!!".format(app_name=app_name))
        v_error_short=v_error
    else:
        logger.info("{app_name}: Functional Part of the Process have some errors..!!".format(app_name=app_name))
        output_data_count=0
        if len(v_error) > 500:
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
            
    
    v_raw_folder_name=v_output_path
    update_info_dict={'ID-Key':v_key_val,'raw_ingest_start_time':v_raw_ingest_start_time,'raw_folder_Name': v_raw_folder_name,'raw_ingest_errors':v_error_short,'raw_data_count':output_data_count}
    response_code,attribute_changed_value = utility_modules.process_log_updation(update_info_dict,v_zone)
    logger.info("{app_name}: process_log_updation response_code: {response_code} & attribute_changed_value={attribute_changed_value} ".format(app_name=app_name,response_code=response_code,attribute_changed_value=attribute_changed_value))
    
    if v_error != "":
        utility_modules.message_content(raw_update_items, v_error, v_layer_type,v_env)
        raise RuntimeError("{app_name}: has failed with ERRORs(However Dynamo Logging is done): {v_error}".format(app_name=app_name,v_error=v_error))
    ############################################### POST-PROCESS LOGGING ACTIVITY ENDS #######################################################
    
    logger.info("{app_name}: Master Job Ending..!!".format(app_name=app_name))
    job.commit()
    
    
    
if __name__ == '__main__':
    v_config_key='modeln-adjitem-raw_load'
    data_fetch(v_config_key)

