import sys
from awsglue.utils import getResolvedOptions
import payment_package_processing

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','config_key'])
v_config_key = args['config_key']
print("config_key=",v_config_key)

payment_package_processing.excel_parsing(v_config_key)