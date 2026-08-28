####################################
# Convert Excel sheet docs to CSV
####################################

import sys
from awsglue.utils import getResolvedOptions

import excel2csv_scar_manual

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)


excel2csv_scar_manual.excel2csv_processing(v_config_key)