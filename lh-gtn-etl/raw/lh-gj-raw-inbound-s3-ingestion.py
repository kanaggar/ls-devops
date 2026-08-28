import sys
from awsglue.utils import getResolvedOptions
import inbound_s3_data_ingestion

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','config_key'])
v_config_key = args['config_key']
print("config_key=",v_config_key)
v_env=args['ENV'].lower().strip()
print("v_env=",v_env)
v_job_id=args['JOB_NAME'].lower().strip()
print("v_job_id=",v_job_id)
inbound_s3_data_ingestion.dynamo_log_entry_init(v_config_key,v_env,v_job_id)