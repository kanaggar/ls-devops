import boto3
from awsglue.utils import getResolvedOptions
from botocore.exceptions import ClientError
import sys
import json
import utility_modules
import datetime
from copy import deepcopy
import logging

args = getResolvedOptions(sys.argv,['BASE_S3_METADATA_PATH','OUTPUT_BUCKET_NAME','OUTPUT_FILE_PREFIX'])

logger = logging.getLogger()
logger.setLevel(logging.INFO)
##logging.DEBUG

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.info("TESTING check..!!")

base_metadata_s3_path=args['BASE_S3_METADATA_PATH'].strip()
print("base_metadata_s3_path=",base_metadata_s3_path)
logger.info("base_metadata_s3_path=",base_metadata_s3_path)

output_bucket_name=args['OUTPUT_BUCKET_NAME'].strip()
output_file_prefix=args['OUTPUT_FILE_PREFIX'].strip() #+v_target_env+"/"

job_types = ["pythonshell"]
v_dataproductname='dlc'
################################### BELOW VARIABLES ARE ONLY TO BE MODIFIED (as per the need) ###############################################################################

#bootstrap_json_file_with_full_path = args['BOOTSTRAP_JSON_CONFIG_WITH_ABSOLUTE_PATH'].strip()
#print("bootstrap_json_file_with_full_path=",bootstrap_json_file_with_full_path)
#bootstrap_json_content = utility_modules.get_json_data_from_s3(bootstrap_json_file_with_full_path)
#print("bootstrap_json_content=",json.dumps(bootstrap_json_content,indent=4))

 
#bootstrap_json_content["cloudformation_glue_job_types"]
#v_aws_accounts =  bootstrap_json_content["aws_accounts_mapping"]
#v_aws_regions = bootstrap_json_content["aws_regions"]
#v_aws_role_cross_env_mapping =  bootstrap_json_content["aws_role_cross_env_mapping"]
#v_aws_ac_related_path_variables = bootstrap_json_content["aws_ac_related_path_variables_cloudformation"]
#v_variables_cloudformation_with_dict_data = bootstrap_json_content["variables_cloudformation_with_dict_data"]
#v_envs =  bootstrap_json_content["environments"]
#####################################################################################################################################################################


def substitute_variable(cloudformation_template,job_type,variable_name,variable_value):
    if variable_name=='Timeout':
        cloudformation_template["Resources"][job_type]["Properties"]["Timeout"]=variable_value
    elif variable_name=='Name':
        cloudformation_template["Resources"][job_type]["Properties"]["Name"]=variable_value
    elif variable_name=='MaxRetries':
        cloudformation_template["Resources"][job_type]["Properties"]["MaxRetries"]=variable_value
    elif variable_name=='MaxCapacity':
        cloudformation_template["Resources"][job_type]["Properties"]["MaxCapacity"]=variable_value
    elif variable_name=='GlueVersion':
        cloudformation_template["Resources"][job_type]["Properties"]["GlueVersion"]=variable_value
    elif variable_name=='Role':
        cloudformation_template["Resources"][job_type]["Properties"]["Role"]=variable_value
    elif variable_name=='Description':
        cloudformation_template["Resources"][job_type]["Properties"]["Description"]=variable_value
    elif variable_name=='Tags':
        cloudformation_template["Resources"][job_type]["Properties"]["Tags"]=variable_value
        
    elif variable_name=='WorkerType':
        if job_type =='glueetl':
            cloudformation_template["Resources"][job_type]["Properties"]["WorkerType"]=variable_value
        else:
            raise ValueError("INVALID variable {} ,for job_type={}".format(variable_name,job_type))
    elif variable_name=='NumberOfWorkers':
        if job_type =='glueetl':
            cloudformation_template["Resources"][job_type]["Properties"]["NumberOfWorkers"]=variable_value
        else:
            raise ValueError("INVALID variable name {} ,for job_type={}".format(variable_name,job_type))
            
    elif variable_name=='PythonVersion':
        cloudformation_template["Resources"][job_type]["Properties"]["Command"]["PythonVersion"]=variable_value
    elif variable_name=='ScriptLocation':
        cloudformation_template["Resources"][job_type]["Properties"]["Command"]["ScriptLocation"]=variable_value
    elif variable_name=='Connections':
        if variable_value == []:
            print("Deleting CONNECTIONS Variable from cloudformation_template, when input is empty list")
            del cloudformation_template["Resources"][job_type]["Properties"]["Connections"]
        else:
            print("Updating CONNECTIONS Variable from cloudformation_template, when input is Non-empty list")
            cloudformation_template["Resources"][job_type]["Properties"]["Connections"]["Connections"]=variable_value
    elif variable_name=='DefaultArguments':
        cloudformation_template["Resources"][job_type]["Properties"]["DefaultArguments"]=variable_value
    elif variable_name=='MaxConcurrentRuns':
        cloudformation_template["Resources"][job_type]["Properties"]["ExecutionProperty"]["MaxConcurrentRuns"]=variable_value
    else:
        print("UNKNOWN variable_name ={}, Hence umable to Substitute".format(variable_name))
    return cloudformation_template


for job_type in job_types:
    print("job_type=",job_type)
    cfn_template_json_file='{job_type}_template.json'.format(job_type=job_type)
    print("cfn_template_json_file=",cfn_template_json_file)
    logger.info("cfn_template_json_file=",cfn_template_json_file)
    metadata_json_file='{job_type}_job_configs.json'.format(job_type=job_type)
    print("metadata_json_file=",metadata_json_file)
    logger.info("metadata_json_file=",metadata_json_file)
    
    logger.info("base_metadata_s3_path/cfn_template_json_file",base_metadata_s3_path+"/"+cfn_template_json_file)
    cloudformation_template = utility_modules.get_json_data_from_s3(base_metadata_s3_path+"/"+cfn_template_json_file)
    print("cloudformation_template is read from s3")
    cloudformation_template_copy = deepcopy(cloudformation_template)
    
    variables_dict_multi = utility_modules.get_json_data_from_s3(base_metadata_s3_path+"/input_configs/"+metadata_json_file)
    print("Related cloudformation_template is read from s3")
        
    print("Starting Updates variables_dict")
    for variables_dict in variables_dict_multi:
        print("BEFORE Updates variables_dict:",variables_dict)
        
        print("====>>>Retained cloudformation_template=",cloudformation_template)
        cloudformation_template=deepcopy(cloudformation_template_copy)
        print("====>>>Overwritten cloudformation_template=",cloudformation_template)


        for variable_name in variables_dict:
            variable_value=variables_dict[variable_name]
            print(variable_name,variable_value)
            cloudformation_template=substitute_variable(cloudformation_template,job_type,variable_name,variable_value)
        
        # Convert data to JSON format
        cloudformation_template_output_file = json.dumps(cloudformation_template,indent=4)
        print("cloudformation_template_output_file Content:\n",cloudformation_template_output_file)
        
        output_file_name=output_file_prefix+"gjobs/gj-"+variables_dict["Name"]["Fn::Sub"].replace("_","-").replace("${DataProductName}",v_dataproductname).split("Environment}-")[1]+".json"
        print("CFN substituted output file name:{}".format(output_file_name))
        
        utility_modules.write_file_to_s3(output_bucket_name,output_file_name,cloudformation_template_output_file)
        print("Substituted template is saved to : s3://{}/{}".format(output_bucket_name,output_file_name))
