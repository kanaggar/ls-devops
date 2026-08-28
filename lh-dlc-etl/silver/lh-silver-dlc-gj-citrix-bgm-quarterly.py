import sys
from awsglue.utils import getResolvedOptions

import bgm_quarterly_excel2csv


args = getResolvedOptions(sys.argv, ['ENV', 'JOB_NAME', 'config_key'])
print(args)
v_config_key = args['config_key']
print("config_key=",v_config_key)

bgm_quarterly_excel2csv.excel2csv_processing(v_config_key)










