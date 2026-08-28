import sys
from awsglue.utils import getResolvedOptions
import source_database_ingestion

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME'])

v_config_keys=[
'modeln-adj-raw_load',
'modeln-bunit-raw_load',
'modeln-cpgrp-raw_load',
'modeln-prod-raw_load',
'modeln-prodchar-raw_load',
'modeln-v_ttbc-raw_load',
'modeln-cppt-raw_load',
'modeln-charitm-raw_load',
'modeln-charset-raw_load',
'modeln-adjreq-raw_load',
'modeln-cont-raw_load',
'modeln-stlmnt-raw_load',
'modeln-stlmntmthd-raw_load',
'modeln-status-raw_load',
'modeln-submdat-raw_load',
'modeln-submitem-raw_load'
]
##'modeln-adjitem-raw_load'

for v_config_key in v_config_keys:
    print("Starting for config_key=",v_config_key)
    source_database_ingestion.data_fetch(v_config_key)
    print("Ending for config_key=",v_config_key)