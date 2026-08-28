import sys
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.sql import SparkSession
from pyspark.sql.functions import expr, input_file_name, regexp_extract
import datetime
import utility_modules
import pandas as pd

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME'])


def rds_load(v_distinct_paths_to_read,v_input_data_format,v_target_table_name):

    app_name=v_target_table_name
    spark = SparkSession.builder.appName(app_name).getOrCreate()
    glueContext = GlueContext(spark)
    logger = glueContext.get_logger()
    
    try:
        v_env=args['ENV'].lower().strip()
        print("v_env=",v_env)
        AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV,APP = utility_modules.get_aws_paramteres(v_env)
       
        spark = SparkSession.builder.appName(app_name).getOrCreate()
        glueContext = GlueContext(spark)
        logger = glueContext.get_logger()
        job = Job(glueContext)
        job.init(app_name, args)
        logger.info("{app_name}: Master Job starting.. ".format(app_name=app_name))


        ######################################################################################################
        current_ts = datetime.datetime.now()
        current_ts_formatted2 = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        v_rds_start_time = current_ts_formatted2
        ###########################################################################################################
        
        ############################################### PRE-PROCESS LOGGING ACTIVITY ENDS #######################################################
        
        logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))
        secret_name='{APP}-{ENV}-aurora-postgress-gtn_app_user'.format(APP=APP,ENV=ENV)
        region_name=AWS_REGION_NAME
        username, password, url, driver_class = utility_modules.get_secret(secret_name,region_name)
        logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))
        
        ######################################################################################################
        logger.info("{app_name}: Source data would be Fetched using s3 scan from : {v_distinct_paths_to_read}".format(app_name=app_name,v_distinct_paths_to_read=v_distinct_paths_to_read))
        
        #try:
        logger.info("{app_name}: Starting S3 data Fetch,v_input_data_format={v_input_data_format}".format(app_name=app_name,v_input_data_format=v_input_data_format))
        
        if v_input_data_format == 'csv':
            df_read_s3 = spark.read.option("header",True).option("inferSchema",True)\
                            .csv(*v_distinct_paths_to_read)
        elif v_input_data_format == 'parquet':
            df_read_s3 = spark.read.format(v_input_data_format).option("inferSchema",True).load(*v_distinct_paths_to_read)
        else:
            raise ValueError("Not coded/supported yet, the input data format(so far supported csv,parquet),current given input format is:v_input_data_format={}".format(v_input_data_format))
        
        logger.info("{app_name}: S3 data Fetch DF created schema is: {v_schema}".format(app_name=app_name,v_schema=df_read_s3.schema))
        
        v_spark_write_mode="overwrite"
        
        logger.info("{app_name}: Starting data write onto RDS: {v_target_table_name} ".format(app_name=app_name,v_target_table_name=v_target_table_name))
        df_read_s3.write\
            .format("jdbc")\
            .mode(v_spark_write_mode)\
            .option("url",url)\
            .option("driver",driver_class)\
            .option("dbtable",v_target_table_name)\
            .option("user",username)\
            .option("password",password)\
            .option("numPartitions",10)\
            .save()
        
        logger.info("{app_name}: Ending RDS write at: {v_target_table_name}".format(app_name=app_name,v_target_table_name=v_target_table_name))
        logger.info("{app_name}: Master Job Ending.!!".format(app_name=app_name))
        job.commit()
    except Exception as e:
        v_error = str(e)
        v_output_path = ""
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name,v_error=v_error))



v_distinct_paths_to_read=["s3://lfs-lh-nonprod-raw-us-east-1-711121657991/test_folder/jde_test/"]
v_input_data_format='csv'
v_target_table_name='gtn_app.gts_dec_2023_temp'

rds_load(v_distinct_paths_to_read,v_input_data_format,v_target_table_name)