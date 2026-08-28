import sys
import psycopg2
from awsglue.utils import getResolvedOptions
import datetime
import logging
import boto3
import utility_modules

args = getResolvedOptions(sys.argv, ['JOB_NAME','ENV','config_key'])

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.info("TESTING check..!!")
#v_config_key='jde-gross_trade_sales_report-rds_load'
v_config_key=args['config_key'].strip()
############################################################################################################################################
    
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
    query = config_record["query"]
    
    print("OP query:", query)    
    print("FINAL QRY:",""" {query} """.format(query=query))
    
    #raise ValueError("EXIT CUSTOM 123")
    ######################################################################################################
    
    logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))
    username, password, url, driver_class = utility_modules.get_secret(secret_name, region_name)
    logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))
    
    ######################################################################################################

    logger.info("url=",url)
    host=url.split("://")[1].split(":")[0]
    database=url.split("/")[-1]
    

    conn = psycopg2.connect(
        host=host,
        database=database,
        user=username,
        password=password
        )
    
    cur = conn.cursor()
    #cur.execute("CALL gtn_app.proc_xyz();")
    #cur.execute("TRUNCATE TABLE gtn_app.xyz;")
    
    #cur.execute("select * from gtn_app.jde_lfs_us_gross_trade_sales_report_temp limit 5;")
    ## Alternatively, fetch all rows at once
    #rows = cur.fetchall()
    #for row in rows:
    #    print(row)

    #cur.execute(""" ALTER TABLE gtn_app.jde_lfs_us_gross_trade_sales_report_temp DROP COLUMN "ORDER_TYPE";ALTER TABLE gtn_app.jde_lfs_us_gross_trade_sales_report_temp DROP COLUMN "CUSTOMER_GROUPING_DESCR";ALTER TABLE gtn_app.jde_lfs_us_gross_trade_sales_report_temp DROP COLUMN "SALES_CHANNEL_CODE";ALTER TABLE gtn_app.jde_lfs_us_gross_trade_sales_report_temp DROP COLUMN "SALES_CHANNEL_DESCR";ALTER TABLE gtn_app.jde_lfs_us_gross_trade_sales_report_temp DROP COLUMN "CASH_S_ADJUDICATED_CODE";ALTER TABLE gtn_app.jde_lfs_us_gross_trade_sales_report_temp DROP COLUMN "CASH_S_ADJUDICATED_DESCR";ALTER TABLE gtn_app.jde_lfs_us_gross_trade_sales_report_temp DROP COLUMN "ITEM_CATEGORY_DESCRIPTION";ALTER TABLE gtn_app.jde_lfs_us_gross_trade_sales_report_temp DROP COLUMN "ITEM_ESSBASE_CODE";ALTER TABLE gtn_app.jde_lfs_us_gross_trade_sales_report_temp DROP COLUMN "ITEM_ESSBASE_CODE_DESCR_1";ALTER TABLE gtn_app.jde_lfs_us_gross_trade_sales_report_temp DROP COLUMN "ITEM_ESSBASE_CODE_DESCR_2"; """)

    cur.execute(""" {query} """.format(query=query))
    # Alternatively, fetch all rows at once
    rows = cur.fetchall()
    for row in rows:
        print(row)
    
    conn.commit()
    logger.info("{app_name}: Connection Commit is done in PG".format(app_name=app_name))
    cur.close()
    conn.close()
    
    logger.info("{app_name}: process_log_df Write onto RDS copleted..!!!".format(app_name=app_name))

except Exception as e1:
    v_error=str(e1)
    logger.info("{app_name}: Got some exception, details of the error:{error}".format(app_name=app_name,error=v_error))
    #utility_modules.message_content(error_update_items,v_error,v_layer_type)
    raise e1


