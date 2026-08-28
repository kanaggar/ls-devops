import sys
from awsglue.utils import getResolvedOptions

import bronze2silver

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

bronze2silver.bronze_bucket2silver_bucket(v_config_key)
#excel2csv_processing(v_config_key)