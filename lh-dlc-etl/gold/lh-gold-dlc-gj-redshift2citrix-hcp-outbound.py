import sys
from awsglue.utils import getResolvedOptions
import move_redshift_citrix_s3_global_hcp

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','config_key','SSM_PARAMETER_NAME'])
v_config_key = args['config_key']
print("config_key=",v_config_key)

#Call the main function
move_redshift_citrix_s3_global_hcp.create_otr_dashboard_report(v_config_key)