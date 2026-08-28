import sys
from awsglue.utils import getResolvedOptions
import incr_dedup

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','config_key'])
v_config_key = args['config_key']
print("config_key=",v_config_key)

incr_dedup.data_dedup_incr_gen(v_config_key)
print("Ending for config_key=",v_config_key)
    