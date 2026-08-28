import sys
import os
import json
import boto3
from datetime import datetime, timezone
import time
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


def to_time(time_str):
    return datetime.strptime(time_str, "%H:%M:%S").time()


def getting_config(current_time):
    config_key = None
    print(f"current_time : {current_time}")
    if to_time('01:12:00') <= current_time < to_time('01:18:00'):
        config_key = 'master_config_24'
    elif to_time('01:18:00') <= current_time < to_time('01:24:00'):
        config_key = 'master_config_25'
    elif to_time('01:24:00') <= current_time < to_time('01:30:00'):
        config_key = 'master_config_26'
    elif to_time('01:30:00') <= current_time < to_time('01:36:00'):
        config_key = 'master_config_27'
    elif to_time('01:36:00') <= current_time < to_time('01:42:00'):
        config_key = 'config_excep_1_29'
    elif to_time('01:42:00') <= current_time < to_time('01:48:00'):
        config_key = 'config_18'
    elif to_time('01:48:00') <= current_time < to_time('01:54:00'):
        config_key = 'config_19'
    elif to_time('01:54:00') <= current_time < to_time('02:00:00'):
        config_key = 'config_2'
    elif to_time('02:00:00') <= current_time < to_time('02:06:00'):
        config_key = 'config_20'
    elif to_time('02:06:00') <= current_time < to_time('02:12:00'):
        config_key = 'config_21'
    elif to_time('02:12:00') <= current_time < to_time('02:18:00'):
        config_key = 'config_22'
    elif to_time('02:18:00') <= current_time < to_time('02:24:00'):
        config_key = 'config_23'
    elif to_time('02:24:00') <= current_time < to_time('02:30:00'):
        config_key = 'config_3'
    elif to_time('02:30:00') <= current_time < to_time('02:36:00'):
        config_key = 'config_4'
    elif to_time('02:36:00') <= current_time < to_time('02:42:00'):
        config_key = 'config_sell_in_sell_out'
    elif to_time('02:42:00') <= current_time < to_time('02:48:00'):
        config_key = 'config_5'
    elif to_time('02:48:00') <= current_time < to_time('02:54:00'):
        config_key = 'config_6'
    elif to_time('02:54:00') <= current_time < to_time('03:00:00'):
        config_key = 'config_7'
    elif to_time('03:00:00') <= current_time < to_time('03:06:00'):
        config_key = 'config_8'
    elif to_time('03:06:00') <= current_time < to_time('03:12:00'):
        config_key = 'config_9'
    elif to_time('03:12:00') <= current_time < to_time('03:18:00'):
        config_key = 'config_excep_1_28'
    elif to_time('03:18:00') <= current_time < to_time('03:24:00'):
        config_key = 'config_17'
    elif to_time('03:24:00') <= current_time < to_time('03:30:00'):
        config_key = 'config_unload_5jobs'
    elif to_time('03:30:00') <= current_time < to_time('03:36:00'):
        config_key = 'config_5'
    elif to_time('03:36:00') <= current_time < to_time('03:42:00'):
        config_key = 'config_1'
    elif to_time('03:42:00') <= current_time < to_time('03:48:00'):
        config_key = 'config_10'
    elif to_time('03:48:00') <= current_time < to_time('03:54:00'):
        config_key = 'config_11'
    elif to_time('03:54:00') <= current_time < to_time('04:00:00'):
        config_key = 'config_12'
    elif to_time('04:00:00') <= current_time < to_time('04:06:00'):
        config_key = 'config_13'
    elif to_time('04:06:00') <= current_time < to_time('04:12:00'):
        config_key = 'config_14'
    elif to_time('04:12:00') <= current_time < to_time('04:18:00'):
        config_key = 'config_15'
    elif to_time('04:18:00') <= current_time < to_time('04:24:00'):
        config_key = 'config_16'
    elif to_time('04:24:00') <= current_time < to_time('04:30:00'):
        config_key = 'config_24'
    return config_key


def lambda_handler(event, context):
    c = datetime.now()
    print(f"c {c}")
    print(f"timezone: {datetime.now(timezone.utc) }")
    print(datetime.now().astimezone().tzinfo)
    current_time = to_time(c.strftime('%H:%M:%S'))
    print("Starting lambda execution at :", current_time)
    glue_client = boto3.client('glue')

    config_key = getting_config(current_time)
    ##config_key = 'config_temp'
    print("config_data--->", config_key)

    if config_key is None:
        return {
            'statusCode': 200,
            'body': json.dumps("No workflow scheduled at the moment")
        }

    common_gwf = None
    try:
        env = os.environ['Jde_Environment']
        common_gwf = f"lh-{env}-dlc-gwf-etl-jde-to-redshift-pipeline-test"
        print(f"executing :{common_gwf}")
        response = glue_client.start_workflow_run(Name=common_gwf)
        updateRun = glue_client.put_workflow_run_properties(Name=common_gwf, RunId=response['RunId'], RunProperties={'config_name': config_key})
    except Exception as e:
        v_error = str(e)
        logger.error(" ERROR Captured v_error:{v_error}".format(v_error=v_error))

    return {
        'statusCode': 200,
        'body': json.dumps(f'Started workflow {common_gwf} for config {config_key} successfully!')
    }

