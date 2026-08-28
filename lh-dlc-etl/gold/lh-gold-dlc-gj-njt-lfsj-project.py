import sys
from awsglue.utils import getResolvedOptions
import s3_to_redshift_njt_load

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','config_key'])
v_config_key = args['config_key']
print("config_key=",v_config_key)

s3_to_redshift_njt_load.call_proc(v_config_key)