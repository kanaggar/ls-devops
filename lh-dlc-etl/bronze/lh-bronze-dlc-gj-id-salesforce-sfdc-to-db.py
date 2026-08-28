import sys
from awsglue.utils import getResolvedOptions

import salesforce_data_ingestion_id

args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

salesforce_data_ingestion_id.data_fetch(v_config_key)