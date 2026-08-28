import sys
import paramiko
from awsglue.utils import getResolvedOptions

import silver_text2csv

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

silver_text2csv.text2csv_processing(v_config_key)
#excel2csv_processing(v_config_key)