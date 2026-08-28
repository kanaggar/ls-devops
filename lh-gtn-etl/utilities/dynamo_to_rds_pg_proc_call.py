import sys
import psycopg2
from awsglue.utils import getResolvedOptions
import logging
import boto3
import utility_modules

args = getResolvedOptions(sys.argv, ['ENV','job_name','app_name','secret_name','secret_region_name','procedure_to_call'])

###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################

app_name="NA"
v_error = ""
v_layer_type = "DYNAMO_TABLES_DATA_UPSERT_TO_RDS"
rds_update_items = {'glue_job_id': v_layer_type, 'glue_job_run_id': 'NA','app_name': 'NA',
                    'glue_wf_name': 'lfs-gwf-gtn-latest-data-source-refresh' , 'procedure_to_call': 'NA'}

############################################################################################################################################


try:
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    job_name = args['job_name']
    rds_update_items['glue_job_id'] = job_name
    
    v_env=args['ENV'].lower().strip()
    print("v_env=",v_env)
    AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV,APP = utility_modules.get_aws_paramteres(v_env)
    
    app_name = args['app_name']
    secret_name = args['secret_name'].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
    region_name = args['secret_region_name'].format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
    print("secret_name:",secret_name)
    #print("region_name:",region_name)
    
    v_procedure_to_call = args['procedure_to_call']
    
    rds_update_items['app_name'] = app_name
    rds_update_items['procedure_to_call'] = v_procedure_to_call
    rds_update_items['secret_name'] = secret_name
    
    job_run_id = utility_modules.get_glue_job_run_id(job_name)
    #job_run_id = args['JOB_RUN_ID']
    logger.info("{app_name}: JOB_RUN_ID={job_run_id}".format(app_name=app_name, job_run_id=job_run_id))
    
    rds_update_items['glue_job_run_id'] = job_run_id
    
    
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    
    logger.info("{app_name}: Starting the pyshell Job in Glue".format(app_name=app_name))
    
    logger.info("{app_name}: Starting secret Fetch".format(app_name=app_name))
    username, password, url, driver_class = utility_modules.get_secret(secret_name, region_name)
    logger.info("{app_name}: Ending secret Fetch".format(app_name=app_name))
    
    logger.info("url=", url)
    host = url.split("://")[1].split(":")[0]
    database = url.split("/")[-1]


    conn = psycopg2.connect(
        host=host,
        database=database,
        user=username,
        password=password
    )

    cur = conn.cursor()

    logger.info("{app_name}: CALLING PROCEDURE {v_procedure_to_call} in PG".format(app_name=app_name, v_procedure_to_call=v_procedure_to_call))
    cur.execute("CALL {};".format(v_procedure_to_call))
    logger.info("{app_name}: Execution of PROCEDURE {v_procedure_to_call} is done in PG".format(app_name=app_name, v_procedure_to_call=v_procedure_to_call))
    conn.commit()
    logger.info("{app_name}: Connection Commit is done in PG".format(app_name=app_name))
    cur.close()
    conn.close()
    logger.info("{app_name}: Closing the cursor, Finishing the pyshell Job".format(app_name=app_name))

except Exception as e:
    v_error = str(e)
    logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name, v_error=v_error))
    utility_modules.message_content(rds_update_items, v_error, v_layer_type,v_env)
    raise e


    
