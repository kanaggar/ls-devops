import boto3
from awsglue.utils import getResolvedOptions
from botocore.exceptions import ClientError
import sys
import json
import utility_modules
import datetime
import re

args = getResolvedOptions(sys.argv,['ENV','BASE_S3_METADATA_PATH','INITIAL_LOAD_FLAG','JOB_NAME'])

v_glue_job_id=args['JOB_NAME']
v_job_run_id='NA'
incremental_fetch_expr_alteration_dict = ''


try:
    v_env=args['ENV'].lower().strip()
    print("v_env=",v_env)
    
    v_job_run_id = utility_modules.get_glue_job_run_id(v_glue_job_id)

    AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV = utility_modules.get_aws_paramteres(v_env)
    print("*****",AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV)
    
    #raise ValueError("TEST EXIT..!!!")
    
    base_metadata_s3_path=args['BASE_S3_METADATA_PATH'].strip().format(ENV=ENV,AWS_ACCOUNT_ID=AWS_ACCOUNT_ID,AWS_REGION_NAME=AWS_REGION_NAME)
    print("base_metadata_s3_path=",base_metadata_s3_path)
    
    ################################### BELOW VARIABLES ARE ONLY TO BE MODIFIED (as per the need) ###############################################################################

    v_initial_load_flag  = args['INITIAL_LOAD_FLAG'].upper().strip()
    print("v_initial_load_flag=",v_initial_load_flag)
    
    # Create an S3 client
    s3 = boto3.client('s3')
    
    # Set the bucket name and file mask
    bucket_name = base_metadata_s3_path.split("s3://")[1].split("/")[0]
    folder_prefix = 'dlcApp/metadata/'
    file_name_pattern = r'^dlcApp/metadata/dyn_metadata_config_.*\.json$'
    
    # List objects in the bucket with the specified file mask
    try:
        response = s3.list_objects_v2(Bucket=bucket_name, Prefix=folder_prefix)
        metadata_json_files = []
        if 'Contents' in response:
            for obj in response['Contents']:
                file_key = obj['Key']
                if file_key != folder_prefix:  # Exclude the folder prefix itself
                    if re.match(file_name_pattern, file_key):
                        file_key = file_key.split("/")[-1]
                        metadata_json_files.append(file_key)


        print(f"File names in the '{folder_prefix}' folder:")
        for file_name in metadata_json_files:
            print(file_name)

    except Exception as e:
        print(f"Error: {e}")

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
        utility_modules.drop_dynamodb_tables()
        print("Creating Dynamotables freshly..!!")
        #utility_modules.create_dlc_execution_log_table()
        utility_modules.create_dlc_metadata_config_table()
    
    
    current_ts = datetime.datetime.now()
    current_ts_formatted=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    print("current_TIME After deletion Ends=",current_ts_formatted)
    
    
    current_ts = datetime.datetime.now()
    current_ts_formatted=str(current_ts.strftime('%Y-%m-%d %H:%M:%S'))
    print("current_TIME After Dynamo Table Creation Ends=",current_ts_formatted)
    
    
    ### Please DO NOT MODIFY this below one (v_dev_env) !!!!!  #######
    #v_dev_env='nonprod'
    v_create_date_newly_set="No"
    ### Please DO NOT MODIFY this above one (v_dev_env) !!!!!  #######

    for metadata_json_file in metadata_json_files:
        item_dictionary_list = utility_modules.get_json_data_from_s3(base_metadata_s3_path+metadata_json_file)
        print("item_dictionary_list=" ,item_dictionary_list)
        print("TOTAL no. of items to be inserted={}".format(len(item_dictionary_list)))
        
        for item_dictionary in item_dictionary_list:
            ##
            if v_initial_load_flag == "FALSE":
                print("Post Updates item_dictionary:",item_dictionary)
                response_code = utility_modules.put_item_into_metadata_config_table(item_dictionary)
                print(f"put_item_into_metadata_config_table",response_code)
                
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

