import sys
from awsglue.utils import getResolvedOptions
import incr_dedup

## @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','JOB_NAME'])



v_config_keys=[
'modeln-adj-pro_load',
'modeln-bunit-pro_load',
'modeln-cpgrp-pro_load',
'modeln-prod-pro_load',
'modeln-prodchar-pro_load',
'modeln-v_ttbc-pro_load',
'modeln-cppt-pro_load',
'modeln-charitm-pro_load',
'modeln-charset-pro_load',
'modeln-adjreq-pro_load',
'modeln-cont-pro_load',
'modeln-stlmnt-pro_load',
'modeln-stlmntmthd-pro_load',
'modeln-status-pro_load',
'modeln-submdat-pro_load',
'modeln-submitem-pro_load'
]
##'modeln-adjitem-pro_load'

for v_config_key in v_config_keys:
    print("Starting for config_key=",v_config_key)
    incr_dedup.data_dedup_incr_gen(v_config_key)
    print("Ending for config_key=",v_config_key)
    