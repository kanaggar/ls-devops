import boto3
from awsglue.utils import getResolvedOptions
from botocore.exceptions import ClientError
import sys
import json
import utility_modules
import datetime

##args = getResolvedOptions(sys.argv,['ENV','BASE_S3_METADATA_PATH','BOOTSTRAP_JSON_CONFIG_WITH_ABSOLUTE_PATH','INITIAL_LOAD_FLAG','INCREMENTAL_FETCH_EXPR_ALTERATION'])
##args = getResolvedOptions(sys.argv,['ENV','BASE_S3_METADATA_PATH','BOOTSTRAP_JSON_CONFIG_WITH_ABSOLUTE_PATH','INITIAL_LOAD_FLAG','INCREMENTAL_FETCH_EXPR_ALTERATION'])
args = getResolvedOptions(sys.argv,['ENV','BASE_S3_METADATA_PATH','INITIAL_LOAD_FLAG','INCREMENTAL_FETCH_EXPR_ALTERATION','JOB_NAME'])

v_glue_job_id=args['JOB_NAME']
v_job_run_id='NA'
metadata_json_files =["dyn_metadata_config_raw_jobs.json",
                      "dyn_metadata_config_proc_jobs.json",
                      "dyn_metadata_config_rds_load_jobs.json",
                      "dyn_metadata_config_rds_internal_jobs.json"
                      ]

try:
    v_env=args['ENV'].lower().strip()
    print("v_env=",v_env)
    
    v_job_run_id = utility_modules.get_glue_job_run_id(v_glue_job_id)

    AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV,APP = utility_modules.get_aws_paramteres(v_env)
    print("*****",AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV,APP)
    
    #raise ValueError("TEST EXIT..!!!")
    
    base_metadata_s3_path=args['BASE_S3_METADATA_PATH'].strip().format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
    print("base_metadata_s3_path=",base_metadata_s3_path)
    
    ################################### BELOW VARIABLES ARE ONLY TO BE MODIFIED (as per the need) ###############################################################################
    #bootstrap_json_file_with_full_path = args['BOOTSTRAP_JSON_CONFIG_WITH_ABSOLUTE_PATH'].strip().format(APP=APP,ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
    #print("bootstrap_json_file_with_full_path=",bootstrap_json_file_with_full_path)
    #bootstrap_json_content = utility_modules.get_json_data_from_s3(bootstrap_json_file_with_full_path)
    #print("bootstrap_json_content=",bootstrap_json_content)
    v_initial_load_flag  = args['INITIAL_LOAD_FLAG'].upper().strip()
    print("v_initial_load_flag=",v_initial_load_flag)
    
    ##incremental_fetch_expr
    try:
        incremental_fetch_expr_alteration_dict = json.loads(args['INCREMENTAL_FETCH_EXPR_ALTERATION'])
    except Exception:
        print("Inside Exception")
        incremental_fetch_expr_alteration_dict = {"modeln-adjitem-raw_load":"24_MONTHS","jde-gross_trade_sales_report-raw_load":"2_MONTHS","modeln-mco_report_build-rds_load":"24_MONTHS"}
    
    print("incremental_fetch_expr_alteration_dict=",incremental_fetch_expr_alteration_dict)
    print(type(incremental_fetch_expr_alteration_dict))    
    
    #metadata_json_files = bootstrap_json_content["metadata_json_files_dynamo_config"]
    #v_aws_accounts = bootstrap_json_content["aws_accounts_mapping"]
    #v_aws_regions = bootstrap_json_content["aws_regions"]
    #v_s3_path_variables = bootstrap_json_content["dynamo_s3_path_variables_to_update"]
    #v_envs = bootstrap_json_content["environments"]
    

    ##############################################################################################################################################################
    
    #if v_target_env not in v_envs:
    #    raise ValueError("Please verify the input parameter for Target Environment..!! it should be in:{} , but passed as {}".format(v_envs,v_target_env))
    
    if v_initial_load_flag not in ['TRUE','FALSE']:
        raise ValueError("Please verify the input parameter v_initial_load_flag for Target Environment..!! it should be in:['TRUE','FALSE'] , but passed as {}".format(v_initial_load_flag))
    
    
    if v_initial_load_flag == 'TRUE':
        current_ts = datetime.datetime.now()
        current_ts_formatted=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        print("current_TIME before deletion starts=",current_ts_formatted)
        print("Seems to be its the Initial LOAD, Hence IF the Dynamo Tables are Existing, they are being dropped & reCreated..!!")
        ##Commenting out the DELETEion of the tables, as per discussion it should not be dropped from CODE
        #utility_modules.drop_dynamodb_tables()
    
        current_ts = datetime.datetime.now()
        current_ts_formatted=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        print("current_TIME After deletion Ends=",current_ts_formatted)
        
        print("Creating Dynamotables freshly..in case of initial LOAD only, but keep in mind,if tables are pre existing then discuss & get Manual/CFN way of deleteion of those tables !!")
        utility_modules.create_gtn_execution_log_table()
        utility_modules.create_gtn_metadata_config_table()

        current_ts = datetime.datetime.now()
        current_ts_formatted=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
        print("current_TIME After Dynamo Table Creation Ends=",current_ts_formatted)
    
    
    ### Please DO NOT MODIFY this below one (v_dev_env) !!!!!  #######
    #v_dev_env='nonprod'
    v_create_date_newly_set="No"
    ### Please DO NOT MODIFY this above one (v_dev_env) !!!!!  #######
    
    #v_dev_region=v_aws_regions[v_dev_env]
    #v_dev_aws_ac=v_aws_accounts[v_dev_env]
    #print("v_dev_region=",v_dev_region)
    #print("v_dev_aws_ac=",v_dev_aws_ac)
    #
    #v_target_region=v_aws_regions[v_target_env]
    #v_target_aws_ac=v_aws_accounts[v_target_env]
    #print("v_target_region=",v_target_region)
    #print("v_target_aws_ac=",v_target_aws_ac)
    
    
    for metadata_json_file in metadata_json_files:
        item_dictionary_list = utility_modules.get_json_data_from_s3(base_metadata_s3_path+"/"+metadata_json_file)
        print("item_dictionary_list=" ,item_dictionary_list)
        print("TOTAL no. of items to be inserted={}".format(len(item_dictionary_list)))
        
        for item_dictionary in item_dictionary_list:
            ##
            if v_initial_load_flag == "FALSE":
                if item_dictionary["ID-Key"] in list(incremental_fetch_expr_alteration_dict.keys()):
                    ###Overwrite the incremental_fetch_expr values for incremental runs(NON-Initial Runs))
                    item_dictionary["incremental_fetch_expr"]=incremental_fetch_expr_alteration_dict[item_dictionary["ID-Key"]]
        
            if v_create_date_newly_set.upper() == "YES":
                try:
                    v_create_date=item_dictionary["create_date"]
                    print("Original FILE SET v_create_date={}".format(v_create_date))
                except Exception:
                    print("Original FILE was not SET")
                    
                current_ts = datetime.datetime.now()
                current_ts_formatted=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
                print("current_ts_formatted=",current_ts_formatted)
                item_dictionary["create_date"]=current_ts_formatted
                print("Overriding Original FILE SET to current_ts_formatted={}".format(current_ts_formatted))
    
            ##if v_target_env != v_dev_env:
            ##    for e in v_s3_path_variables:
            ##        try:
            ##            tmp=item_dictionary[e]
            ##            tmp=tmp.replace(v_dev_env,v_target_env).replace(v_dev_region,v_target_region).replace(v_dev_aws_ac,v_target_aws_ac)
            ##            print("TEMP VAL=",tmp)
            ##            item_dictionary[e]=tmp
            ##        except Exception as e1:
            ##            print("Warning!:Key Absent potentially:{}".format(e1))
            
            print("Post Updates item_dictionary:",item_dictionary)
            response_code = utility_modules.put_item_into_metadata_config_table(item_dictionary)
            print(f"put_item_into_metadata_config_table",response_code)

except Exception as e1:
    print("Got some exception, details of the error:{}".format(e1))
    items_dict = {'glue_job_run_id': v_job_run_id,'glue_job_id': v_glue_job_id}
    error_msg=str(e1)
    layer_type="DYNAMO_TABLES_CREATION_WITH_CONFIG_ADDITION"
    utility_modules.message_content(items_dict,error_msg,layer_type,v_env)
    raise e1

