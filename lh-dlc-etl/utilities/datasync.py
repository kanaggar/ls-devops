import sys
import psycopg2
from awsglue.utils import getResolvedOptions
import datetime
import logging
import boto3
import utility_modules
import time


args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'SSM_PARAMETER_NAME','TABLE_TO_COPY', 'REDSHIFT_DATASHARE_SECRET'])

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client('s3')

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
def execute_job():
    table_list=args['TABLE_TO_COPY'].split(',')
    logger.info("check table values",table_list)
    for v_table_to_copy in table_list:
        print("table_to_copy=", v_table_to_copy)
        try:
            execute_job_v1(v_table_to_copy.strip())
        except Exception as exception:
            print(f"error encountered for table {v_table_to_copy}: {exception}")


def execute_job_v1(v_table_name):
    logger.info(f"args = {args}")
    app_name = 'PROD_DATASYNC'
    logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))
    username, password = utility_modules.get_secret(args['REDSHIFT_DATASHARE_SECRET'])
    logger.info("{app_name}: Starting SSM Fetch".format(app_name=app_name))
    ssm_client = boto3.client('ssm')
    v_ssm_parameter_name = args['SSM_PARAMETER_NAME']
    response = ssm_client.get_parameter(
        Name=v_ssm_parameter_name,
        WithDecryption=False  # Set to True if the parameter is encrypted
    )
    # Extract the value from the response
    parameter_value = response['Parameter']['Value']
    # Remove the prefix
    connection_info = parameter_value.replace("jdbc:redshift://", "")
    # Split remaining string into host, port, and database
    host_port_database = connection_info.split("/")

    # Extract host and port
    host_port = host_port_database[0].split(":")
    host = host_port[0]
    port = int(host_port[1])

    # Extract database
    dbname = host_port_database[1]

    logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))
    v_error = ''
    conn = None
    try:
        conn = psycopg2.connect(host=host, port=port, database=dbname, user=username, password=password)
    except Exception as e:
        raise RuntimeError(f"Could not get redshift connection for secret name {args['REDSHIFT_DATASHARE_SECRET']}")
    move_prod_to_preprod(conn, v_table_name, app_name)
    
def move_prod_to_preprod(conn, table_name, app_name):
    if '.' not in table_name:
        raise ValueError("Invalid Table Name Format Check Table Name")
    if "lh_prod_db." in table_name:
        raise ValueError("Invalid input: Table Name should not contain lh_prod_db")
    logger.info(table_name)
    delete_query = f'delete from {table_name}'
    insert_query = f'insert into {table_name} select * from lh_prod_db.{table_name}'
    cur = conn.cursor()
    logger.info(f"{app_name} : executing query = {delete_query} ")
    cur.execute(delete_query)
    logger.info(f"{app_name} : executing query = {insert_query} ")
    cur.execute(insert_query)
    conn.commit()


execute_job()