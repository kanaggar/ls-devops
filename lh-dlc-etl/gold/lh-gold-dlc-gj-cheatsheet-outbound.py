import sys
from awsglue.utils import getResolvedOptions
import gvd_cheatsheet_redshift_to_outbound_load

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
v_config_key = args['config_key']
print("config_key=", v_config_key)

gvd_cheatsheet_redshift_to_outbound_load.call_proc(v_config_key)