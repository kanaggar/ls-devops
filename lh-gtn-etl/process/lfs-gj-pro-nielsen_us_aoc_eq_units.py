import sys
from awsglue.utils import getResolvedOptions
import common_nielsen_tsv2csv_conversion

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','config_key'])
v_config_key = args['config_key']
print("config_key=",v_config_key)

common_nielsen_tsv2csv_conversion.tsv2csv_processing(v_config_key)