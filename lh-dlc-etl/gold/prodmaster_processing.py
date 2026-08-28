import logging
import sys

from awsglue.utils import getResolvedOptions

import datetime
import utility_modules
from csv import QUOTE_ALL
import numpy as np
import ast
import re
import pandas as pd
import boto3
import io
from fuzzywuzzy import fuzz
from fuzzywuzzy import fuzz, process
import os
import datetime
import psycopg2
from psycopg2.extras import execute_values



args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key','SSM_PARAMETER_NAME'])

logger = logging.getLogger()
logger.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

def get_missing_records(source_df,out_df):
    #strips only
    source_df = source_df[source_df['product_type'].str.contains('strips', case=False)]
    #source_df['EMEA_Product_Report']=''

    source_df_renamed = source_df.rename(columns={
    'product_ims': 'vendor_brand',
    'pack_ims': 'vendor_product',
    'manufacturer_ims': 'vendor_manufacturer',
    'country_ims': 'country',
    'manufacturer_client': 'lfs_manufacturer',
    'brand': 'lfs_brand'
})
    source_df_renamed['vendor'] = 'IQVIA'
    #source_df_renamed['pack_size'] = ''  # This field is blank as specified
    source_df_renamed['pack_size'] = None

    
    # Define columns to compare
    compare_columns = ['vendor_brand', 'vendor_product', 'vendor_manufacturer', 'country']

    # Merge dataframes to find entries in source_df that are not in out_df
    merged_df = source_df_renamed.merge(out_df, on=compare_columns, how='left', indicator=True)
    missing_products_df = merged_df[merged_df['_merge'] == 'left_only'].drop(columns=['_merge'])
    missing_products_df = missing_products_df.loc[:, ~missing_products_df.columns.str.endswith('_y')]
    missing_products_df.columns = [col.rstrip('_x') for col in missing_products_df.columns]
    
    cols_to_be_retrieved = [
    "vendor",
    "country",
    "vendor_manufacturer",
    "vendor_brand",
    "vendor_product",
    "pack_size",
    "lfs_manufacturer",
    "lfs_brand",
    "insert_date",
    "file_name"
    ]

    #print(cols_to_be_retrieved)
    print("missing df is")
    print(missing_products_df[cols_to_be_retrieved].reset_index(drop=True))
    return missing_products_df[cols_to_be_retrieved].reset_index(drop=True)

def append_df_to_redshift(df, conn, schema,table_name, columns):
    """
    Appends data from a pandas DataFrame to an existing Redshift table.
    
    """
    compare_columns = ['vendor_brand', 'vendor_product', 'vendor_manufacturer', 'country']

    df = df.drop_duplicates(subset=compare_columns, keep='first').reset_index(drop=True)

    print("df in append")
    print(df)

    try:
        # Create a cursor object
        cur = conn.cursor()       
        columns_list = [col.strip() for col in columns.split(',')]  # Split by comma and remove any extra spaces

        # Convert the DataFrame to a list of tuples
        data_tuples = [tuple(x) for x in df[columns_list].to_numpy()]

        # Create the SQL insert query
        insert_query = f"INSERT INTO {schema}.{table_name} ({', '.join(columns_list)}) VALUES %s"
        print(insert_query)
        # Use execute_values for efficient bulk insertion
        execute_values(cur, insert_query, data_tuples)

        # Commit the transaction
        conn.commit()

        print(f"Successfully appended {len(df)} rows to {table_name}.")

    except Exception as e:
        print(f"Error while appending to Redshift: {e}")
        conn.rollback()

    finally:
        # Close the cursor
        cur.close()




#def get_output_df(source_df,out_df,sender, recipient, subject, body, aws_region,bucket):
def get_output_df(source_df,out_df):

    not_strips = source_df[~source_df['product_type'].str.contains('strips', case=False)]
    source_df = source_df[source_df['product_type'].str.contains('strips', case=False)]
    source_df=get_missing_records(source_df,out_df)
    print("len missing products")
    print(len(source_df))
    print(source_df)
    print("no strips")
    print(len(not_strips))
    print(not_strips.head(15))
    if not source_df.empty:
        print("source not empty")
        source_df['vendor_brand'] = source_df['vendor_brand'].astype(str).fillna('')           
        out_df['vendor_brand'] = out_df['vendor_brand'].astype(str).fillna('')
        out_df['vendor_brand'] = out_df['vendor_brand'].str.strip()
        source_df['vendor_brand'] = source_df['vendor_brand'].str.strip()
        processed_rows = []
        low_score_rows=[]        
        print(source_df)
        return source_df
          

def transform_input_df(source_df,out_df):
    source_df = source_df['product_type'].str.contains('strips', case=False)

    source_df_renamed = source_df.rename(columns={
    'product_ims': 'Vendor brand',
    'pack_ims': 'Vendor product',
    'manufacturer_ims': 'Vendor Manufacturer',
    'country_ims': 'Country',
    'manufacturer_client': 'LFS Manufacturer',
    'EMEA_Product_Report': 'LFS brand'
    })
    source_df_renamed['Vendor'] = 'IQVIA'
    source_df_renamed['Pack Size'] = ''  # This field is blank as specified
    
    
    # Define columns to compare
    compare_columns = ['Vendor brand', 'Vendor product', 'Vendor Manufacturer', 'Country']

    # Merge dataframes to find entries in source_df that are not in out_df
    merged_df = source_df_renamed.merge(out_df, on=compare_columns, how='left', indicator=True)
    missing_products_df = merged_df[merged_df['_merge'] == 'left_only'].drop(columns=['_merge'])
    missing_products_df = missing_products_df.loc[:, ~missing_products_df.columns.str.endswith('_y')]
    missing_products_df.columns = [col.rstrip('_x') for col in missing_products_df.columns]
    
    cols_to_be_retrieved = [
    "Vendor",
    "Country",
    "Vendor Manufacturer",
    "Vendor brand",
    "Vendor product",
    "Pack Size",
    "LFS Manufacturer",
    "LFS brand"
    ]

    #print(cols_to_be_retrieved)
    print("missing df is")
    print(source_df_renamed[cols_to_be_retrieved].reset_index(drop=True))
    return source_df_renamed[cols_to_be_retrieved].reset_index(drop=True)
    

def prodmaster_process_table(v_config_key):
    v_env = args['ENV'].lower().strip()
    logger.info("Environment = {v_env}".format(v_env=v_env))
    job_id = args['JOB_NAME']
    logger.info("JOB_ID={job_id}".format(job_id=job_id))

    AWS_ACCOUNT_ID, AWS_REGION_NAME, ENV = utility_modules.get_aws_paramteres(v_env)
    out_s3_path = 's3://lh-{ENV}-silver-s3-{AWS_REGION_NAME}-{AWS_ACCOUNT_ID}/automation/iqvia/global_mapping/mapping-demo.xlsx'.format(ENV=ENV,AWS_REGION_NAME=AWS_REGION_NAME,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID )


    current_ts = datetime.datetime.now()
    v_year, v_month, v_day = current_ts.year, current_ts.month, current_ts.day

    v_process_start_time = str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    logger.info("current_ts_formatted = {v_process_start_time}".format(v_process_start_time=v_process_start_time))

    ######################################################################################################
    response = utility_modules.scan_dynamo_config_by_key(v_config_key)
    response_code = response['ResponseMetadata']['HTTPStatusCode']
    if response_code != 200:
        raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))

    config_records = response['Items']
    if len(config_records) != 1:
        raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))

    config_record = config_records[0]

    app_name = config_record["app_name"]
    logger.info("{app_name}: JOB_ID={job_id}".format(app_name=app_name, job_id=job_id))

    job_run_id = utility_modules.get_glue_job_run_id(job_id)
    logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))

    v_data_source = config_record["source"]
    v_ingestion_subject = config_record["ingestion_subject"]
    v_output_file_name = config_record.get('output_file_name', 'output.csv')
    v_headers = config_record.get('headers', '')
    #v_sender_email = config_record.get('sender_email', '')
    #v_recipient_email=config_record.get("recipient_email",'')
    #v_recipient_email = v_recipient_email.strip("[]").split(",")
    #v_subject=config_record.get("subject",'').format(ENV=ENV)
    #v_body=config_record.get("body_text",'')
    secret_name = config_record["secret_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                          AWS_REGION_NAME=AWS_REGION_NAME)
    region_name = config_record["secret_region_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,
                                                                 AWS_REGION_NAME=AWS_REGION_NAME)
    v_base_s3_output_path = config_record["base_s3_output_path"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
    #v_output_s3_folder = config_record['output_folder']
    #v_process = config_record["RDS_pickup_location"]
    v_redshift_schema_target = config_record["target_redshift_schema"]
    v_target_table_name = config_record["target_table_name"]

    v_redshift_schema_source = config_record["source_redshift_schema"]
    v_source_table_name = config_record["source_table_name"]
    v_bucket=config_record["bucket_name"].format(ENV=ENV,AWS_REGION_NAME=AWS_REGION_NAME,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID )
    v_wf_name = config_record["wf_name"].format(ENV=ENV)
    print(secret_name)
    v_columns=config_record['columns']
    v_zone = config_record["processing_zone"]
    v_starting_zone = v_zone

    logger.info("{app_name}: Starting the pyshell Job in Glue".format(app_name=app_name))

    logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))
        # username, password, host, dbname, port=utility_modules.get_secret(secret_name)
    username, password = utility_modules.get_secret(secret_name)

    
    logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))

    logger.info("{app_name}: Starting SSM Fetch".format(app_name=app_name))

    v_ssm_parameter_name = args['SSM_PARAMETER_NAME']
    host, dbname, port = utility_modules.ssm_parameter_name(v_ssm_parameter_name)

    logger.info("{app_name}: Ending SSM Fetch".format(app_name=app_name))
    
    
    


    conn = psycopg2.connect(
        host=host,
        port=port,
        database=dbname,
        user=username,
        password=password
    )
    query = f"SELECT * FROM {v_redshift_schema_target}.{v_target_table_name};"

    out_df = pd.read_sql_query(query, conn)
    query_source = f"SELECT * FROM {v_redshift_schema_source}.{v_source_table_name};"
    source_df = pd.read_sql_query(query_source, conn)
    conn.close()

    # Display the DataFrame
    print("df out head is")
    print(out_df.head())
    print("len_df_out")
    print(len(out_df))

    print("df source head is")
    print(source_df.head())
    print("source_df")
    print(len(source_df))

    #df_to_write = get_output_df(source_df,out_df,v_sender_email,v_recipient_email,v_subject,v_body,AWS_REGION_NAME,v_bucket)
    df_to_write = get_output_df(source_df,out_df)

    conn = psycopg2.connect(
    host=host,
    port=port,
    database=dbname,
    user=username,
    password=password
)

# Create a cursor object
    if df_to_write is not None and not df_to_write.empty:
        append_df_to_redshift(df_to_write, conn,v_redshift_schema_target ,v_target_table_name, v_columns)
    else:
        print("no data to write")


    
