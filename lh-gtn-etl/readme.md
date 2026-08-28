
=====================================================================================================================================

All of the ETL Gule python scripts , configuration metadata, cloudformation templates, bootstrap configuration are present here for GTN application.

The following Tree structure has been maintained , in order to organize the scripts according to their functional roles.

gtnApp==>
cfn
bootstrap
metadata
utilities
raw
process
rds
  
this entire directory structure would be deployed into s3 asset bucket & from there would be referenced for Glue jobs.

Cloud formation directory contains output folder inside which environment specific cloudformation templates are placed, would be utilized to deploy to the corresponding AWS environment.



=====================================================================================================================================



~/gtnApp/metadata/
 -> is holding the DEV specific metadata jsons, but these would be modified & deployed by the below script runtime for the respetive environments :


~/gtnApp/utilitieslfs-gj-dynamo_config_metadata_inserts.py => this has few parameters, which can be modified as per the need.

--INITIAL_LOAD_FLAG => 'TRUE'/'FALSE' (By Default from CFN template this param value with be set to string/char 'TRUE', after 1st/Initial run this parameter to be tweaked to set it to 'FALSE' just one-time)


Rest of the parameters would be taken care by the CFN template itself, no need to change unless need any customizations.



=====================================================================================================================================