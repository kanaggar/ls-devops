import sys
import paramiko
from awsglue.utils import getResolvedOptions

import citrix_latestfile_bronze_gvd4 as citrix_latestfile_bronze

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

citrix_latestfile_bronze.citrix_to_s3(v_config_key)