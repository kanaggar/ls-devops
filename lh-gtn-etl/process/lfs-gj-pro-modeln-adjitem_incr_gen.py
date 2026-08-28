import sys
from awsglue.utils import getResolvedOptions
import incr_dedup

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME'])

v_config_keys=[
'modeln-adjitem-pro_load'
]

for v_config_key in v_config_keys:
    print("Starting for config_key=",v_config_key)
    incr_dedup.data_dedup_incr_gen(v_config_key)
    print("Ending for config_key=",v_config_key)
    