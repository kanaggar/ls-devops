import sys
from awsglue.utils import getResolvedOptions
import s3_to_rds_load_map_breakdown

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','config_key'])
v_config_key = args['config_key']
print("config_key=",v_config_key)

s3_to_rds_load_map_breakdown.rds_load(v_config_key)