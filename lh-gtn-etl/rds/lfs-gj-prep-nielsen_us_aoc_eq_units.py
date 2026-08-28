import sys
from awsglue.utils import getResolvedOptions
import nielsen_s3_to_rds_load

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','config_key'])
v_config_key = args['config_key']
print("config_key=",v_config_key)

nielsen_s3_to_rds_load.rds_load(v_config_key)