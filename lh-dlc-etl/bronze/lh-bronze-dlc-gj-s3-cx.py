import sys
from awsglue.utils import getResolvedOptions

import s3_cx_bronze

args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

s3_cx_bronze.copy_data_to_bronze_s3(v_config_key)