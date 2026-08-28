import sys
from awsglue.utils import getResolvedOptions

import api_s3_cx_bronze

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

api_s3_cx_bronze.api_to_s3(v_config_key)