import sys
from awsglue.utils import getResolvedOptions

import salesforce_sfdc_json_to_csv

args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

salesforce_sfdc_json_to_csv.convert_to_csv(v_config_key)