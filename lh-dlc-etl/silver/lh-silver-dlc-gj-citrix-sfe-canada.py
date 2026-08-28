import sys
from awsglue.utils import getResolvedOptions

import citrix_sfe_canada_silver

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

citrix_sfe_canada_silver.master_orchestrator(v_config_key)