import sys
from awsglue.utils import getResolvedOptions
import source_database_ingestion

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME','config_key'])
v_config_key = args['config_key']
print("config_key=",v_config_key)

source_database_ingestion.data_fetch(v_config_key)