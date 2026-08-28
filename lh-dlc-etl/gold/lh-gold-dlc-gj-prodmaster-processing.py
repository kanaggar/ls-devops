import sys
import paramiko
from awsglue.utils import getResolvedOptions

import prodmaster_processing

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

prodmaster_processing.prodmaster_process_table(v_config_key)