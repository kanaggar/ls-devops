import sys
from awsglue.utils import getResolvedOptions

import copy_s3_file


args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

copy_s3_file.copy_data_to_silver_s3(v_config_key)










