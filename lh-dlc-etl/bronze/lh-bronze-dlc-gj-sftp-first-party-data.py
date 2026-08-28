import sys
import paramiko
from awsglue.utils import getResolvedOptions

import sftp_s3_first_party_bronze

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

sftp_s3_first_party_bronze.sftp_to_s3(v_config_key)