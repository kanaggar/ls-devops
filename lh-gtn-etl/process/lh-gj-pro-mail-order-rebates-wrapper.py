import sys
from awsglue.utils import getResolvedOptions
import mail_order_rebate_csv_conversion

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','config_key'])
v_config_key = args['config_key']
print("config_key=",v_config_key)

mail_order_rebate_csv_conversion.csv_processing(v_config_key)