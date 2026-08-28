import sys
from awsglue.utils import getResolvedOptions

import commercial_india_excel2csv

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)


commercial_india_excel2csv.excel2csv_processing(v_config_key)