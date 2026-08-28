import sys
from awsglue.utils import getResolvedOptions

import us_cash
## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)
    

us_cash.silver_to_gold(v_config_key)