import sys
import paramiko
from awsglue.utils import getResolvedOptions

import germany_cm_payers_unzip


## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

germany_cm_payers_unzip.sftp_to_s3_zip_to_unzip(v_config_key)
