import sys
from awsglue.utils import getResolvedOptions
import logging
import utility_modules

logger = logging.getLogger()
logger.setLevel(logging.INFO)

### @params: [JOB_NAME]
args = getResolvedOptions(sys.argv, ['ENV','job_name','glue_wf_name','app_name','action'])

v_env=args['ENV'].lower().strip()
print("v_env=",v_env)
job_name = args['job_name']
glue_wf_name = args['glue_wf_name']
app_name = args['app_name']
action = args['action']

update_items = {'glue_wf_name': glue_wf_name, 'glue_job_id': job_name, 'app_name': app_name}

try:

    AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV,APP = utility_modules.get_aws_paramteres(v_env)
        
    ###################################### ERROR LOGGING DICTIONARY FORMATION ,WITH USEFUL DATA  ##############################################
    v_layer_type="SUCCESS_NOTIFICATION"
    

    logger.info("{app_name}: Fetched app_name & glue_wf_name, Will start the Success Notification..!!".format(app_name=app_name))

    v_job_run_id = utility_modules.get_glue_job_run_id(job_name)
    update_items['glue_job_run_id'] = v_job_run_id
    ############################################################################################################################################

    utility_modules.message_content_success(v_env,update_items,action)
    logger.info("{app_name}: Success Notification..Called successfully !! for update_items:{update_items}".format(app_name=app_name,update_items=update_items))
    
except Exception as e1:
    v_error=str(e1)
    logger.error("{app_name}: Got some exception, details of the error:{error}".format(app_name=app_name,error=v_error))
    utility_modules.message_content(update_items,v_error,'WORKFLOW',v_env)
    raise e1