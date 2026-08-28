import sys
from awsglue.utils import getResolvedOptions
import pg_proc_call

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','config_key'])
v_config_key = args['config_key']
print("config_key=",v_config_key)

pg_proc_call.call_proc(v_config_key)