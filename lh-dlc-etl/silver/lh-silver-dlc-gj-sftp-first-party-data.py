import sys
from awsglue.utils import getResolvedOptions

import bronze_to_silver

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

bronze_to_silver.bronze_bucket2silver_bucket(v_config_key)
