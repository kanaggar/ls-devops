import sys
from awsglue.utils import getResolvedOptions
import redshift_to_s3_load

args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','config_key','SSM_PARAMETER_NAME'])
v_config_key = args['config_key']
print("config_key=",v_config_key)

redshift_to_s3_load.call_proc(v_config_key)