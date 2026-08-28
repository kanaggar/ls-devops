import sys
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.sql import SparkSession
import boto3
import json
from botocore.exceptions import ClientError
from pandas import ExcelWriter
import datetime

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['JOB_NAME','S3_OUTPUT_PATH'])

app_name = "EXTRACT_TABLES_VIEWS_DATA"
secret_name = "lfs-d-sm-gtn-aurora-pg"
region_name = "us-east-1"
#v_output_path = 's3://lfs-lh-nonprod-pro-us-east-1-711121657991/extracts'
v_output_path = args['S3_OUTPUT_PATH']

spark = SparkSession.builder.appName(app_name).getOrCreate()
glueContext = GlueContext(spark)
logger = glueContext.get_logger()
args = getResolvedOptions(sys.argv, ['JOB_NAME'])
job = Job(glueContext)
job.init(args['JOB_NAME'], args)
logger.info("{app_name}: Master Job starting..!!".format(app_name=app_name))


def get_secret(v_secret_name, v_region_name):
    # Create a Secrets Manager client
    session = boto3.session.Session()
    client = session.client(
        service_name='secretsmanager',
        region_name=v_region_name
    )
    try:
        get_secret_value_response = client.get_secret_value(
            SecretId=v_secret_name
        )
    except ClientError as e:
        raise e

    # Decrypts secret using the associated KMS key.
    secret = get_secret_value_response['SecretString']
    config = json.loads(secret)
    v_url = config['url']
    v_driver_class = config['driver_class']
    v_username = config['username']
    v_password = config['password']
    return v_username, v_password, v_url, v_driver_class


logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))
username, password, url, driver_class = get_secret(secret_name, region_name)
logger.info("{app_name}: url={url} ,Ending secret Fetch".format(app_name=app_name, url=url))

table_names_list = ['gtn_app.actual_month_qtr_map_dim'
                    ,'gtn_app.bp_essbase_product_map_dim'
                    ,'gtn_app.calced_lifescan_month_dim'
                    ,'gtn_app.cash_flow_months_dim'
                    ,'gtn_app.channel_rebate_mapping_dim'
                    ,'gtn_app.contact_exception_dim'
                    ,'gtn_app.contract_category_dim'
                    ,'gtn_app.customer_channel_map_dim'
                    ,'gtn_app.customer_sales_map_dim'
                    ,'gtn_app.distributor_fees_pct_dim'
                    ,'gtn_app.fiscal_month_dim'
                    ,'gtn_app.hyperion_channel_mapping_dim'
                    ,'gtn_app.item_bp_category_dim'
                    ,'gtn_app.payment_month_factor_dim'
                    ,'gtn_app.plan_month_lag_dim'
                    ,'gtn_app.plan_payment_lag_dim'
                    ,'gtn_app.product_lifescan_dim'
                    ,'gtn_app.products_dim'
                    ,'gtn_app.quarterly_chrgback_rates_dim'
                    ,'gtn_app.quarterly_coupon_rates_dim'
                    ,'gtn_app.quarterly_rebate_status_dim'
                    ,'gtn_app.quarterly_return_rates_dim'
                    ,'gtn_app.sales_mapping_plan_alloc_dim'
                    ,'gtn_app.product_proxy_product_mapping'
                    ,'gtn_app.products_dim_view'
                    ,'gtn_app.ffs_splits_view'
                    ,'gtn_app.mco_splits_view'
                    ,'gtn_app.rebate_pct_view'
                    ,'gtn_app.mco_allocation_view'
                    ,'gtn_app.hubble_data_view'
                    ,'gtn_app.rcw_allocations_view'
                    ,'gtn_app.rcw_allocations_monthly_view'
                    ,'gtn_app.summary_view'
                    #,'gtn_app.rebate_data_modeln_view'
                    # ,'gtn_app.gtn_last_refresh_times_view'
                    #,'gtn_app.latest_job_runs_detailed_view'
                    #,'gtn_app.latest_job_runs_summary_view'
                    ]
dict_df = {}
for table_name in table_names_list:
    df_read_s3 = spark.read\
            .format("jdbc")\
            .option("url", url)\
            .option("driver", driver_class)\
            .option("dbtable", table_name)\
            .option("user", username)\
            .option("password", password)\
            .load()

    pd_df = df_read_s3.toPandas()
    dict_df[table_name.replace('gtn_app.','')] = pd_df

    logger.info("{app_name}: Data extracted from RDS to S3, for table_name/view={table_name}".format(app_name=app_name, table_name=table_name))

current_ts = datetime.datetime.now()
current_ts_formatted=str(current_ts.strftime('%Y%m%d_%H%M%S'))

with ExcelWriter(v_output_path+'/gtn_data_extracts_{}.xlsx'.format(current_ts_formatted)) as writer:
    for key in dict_df.keys():
        dict_df[key].to_excel(writer, sheet_name=key, index=False)

logger.info("{app_name}: Master Job ended..!!".format(app_name=app_name))
job.commit()