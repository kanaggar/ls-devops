import sys
from awsglue.utils import getResolvedOptions
import s3_to_citrix

args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','config_key','SSM_PARAMETER_NAME'])
v_config_key = args['config_key']
print("config_key=",v_config_key)

s3_to_citrix.call_proc(v_config_key)