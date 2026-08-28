import sys
import paramiko
from awsglue.utils import getResolvedOptions

import gj_ga4_users_by_screen_GA4

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

gj_ga4_users_by_screen_GA4.ga_to_s3(v_config_key)