import sys
import paramiko
from awsglue.utils import getResolvedOptions

import gvd3_iqvia_hmr_bronze


## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

gvd3_iqvia_hmr_bronze.sftp_to_s3_zip_to_unzip(v_config_key)
