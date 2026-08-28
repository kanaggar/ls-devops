
####################################
# Convert Excel sheet docs to CSV
####################################

import sys
from awsglue.utils import getResolvedOptions
#import test as excel2csv
import excel2csv_gvd_module_4 as excel2csv

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)


excel2csv.excel2csv_processing(v_config_key)