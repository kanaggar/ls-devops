import boto3
from botocore.exceptions import ClientError
from awsglue.utils import getResolvedOptions
import utility_modules
import logging
import sys
import time
import datetime
import psycopg2

args = getResolvedOptions(sys.argv, ['ENV','config_key'])

logger = logging.getLogger()
logger.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

v_config_key = args['config_key']
v_env = args['ENV'].lower().strip()

#Function to get the parametrisation values
def execute_job(v_config_key,v_env):
    try:
        AWS_ACCOUNT_ID,AWS_REGION_NAME,ENV=utility_modules.get_aws_paramteres(v_env)
        response = utility_modules.scan_dynamo_config_by_key(v_config_key)
        response_code = response['ResponseMetadata']['HTTPStatusCode']
        print(response_code)
        if response_code != 200:
            raise ValueError("scan_dynamo_config_by_key fetch has failed for v_config_key={}".format(v_config_key))
        config_records = response['Items']
        if len(config_records) != 1:
            raise ValueError("scan_dynamo_config_by_key has Either fetched Zero configurations or More than one config records,config_records={}".format(config_records))
        print("Testing")
        config_record = config_records[0]
        bucket_name= config_record["bucket_name"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME)
        print(bucket_name)
        key=config_record["filename"]
        additional_text=config_record["additional_text"]
        sns_topic_name=config_record["sns_topic_name"].format(ENV=ENV)
        print(sns_topic_name)
        sns_topic_arn=config_record["sns_topic_arn"].format(ENV=ENV, AWS_ACCOUNT_ID=AWS_ACCOUNT_ID, AWS_REGION_NAME=AWS_REGION_NAME,sns_topic_name=sns_topic_name)
        app_name=config_record["app_name"]
        wf_name=config_record["wf_name"]
        return bucket_name,key,additional_text,sns_topic_arn,app_name,wf_name,ENV
    except Exception as e:
        v_error=str(e)
        logger.error("{app_name}: ERROR Captured v_error:{v_error}".format(app_name=app_name,v_error=v_error))


# Function to get content from S3 file
def get_s3_file_content(bucket_name, key):
  s3 = boto3.client('s3')
  try:
    response = s3.get_object(Bucket=bucket_name, Key=key)
    content = response['Body'].read().decode('utf-8')
    return content
  except ClientError as e:
      if e.response['Error']['Code'] == "NoSuchKey":
          return None
      else:
          print(f"Error getting file from S3: {e}")
          return None

# Function to send SNS notification with email content
def send_sns_notification(content):
  sns_client = boto3.client('sns')
  if content is None:
      message= "All tables were compared successfully and no variations in the table were found."
      Sub= f"A/B Testing Success, Workflow : {wf_name} succeeded".format(ENV=ENV)
  else:
      message =  additional_text +"\n"+ content 
      Sub= f"A/B Testing Failure, Workflow : {wf_name} succeeded".format(ENV=ENV)
  sns_client.publish(
      TopicArn=sns_topic_arn,
      Message=message,
      Subject=Sub
  )

  print(f"SNS notification sent with content:\n{message}")
  
def delete_s3_file(bucket_name, key):
  s3 = boto3.client('s3')
  try:
    s3.delete_object(Bucket=bucket_name, Key=key)
    print(f"S3 file {key} deleted successfully.")
  except ClientError as e:
    print(f"Error deleting S3 file: {e}")

bucket_name,key,additional_text,sns_topic_arn,app_name,wf_name,ENV=execute_job(v_config_key,v_env)
logger.info(f"{app_name} : Fetched Parameter Values ")
additional_text=additional_text.encode('utf-8').decode('unicode_escape')
print(additional_text)

# Get content from S3 file
s3_content = get_s3_file_content(bucket_name, key)
logger.info(f"{app_name} : Retrieved S3 content ")

# # Check if file was retrieved successfully
if s3_content is not None:
  send_sns_notification(s3_content)
  delete_s3_file(bucket_name, key)
  logger.info(f"{app_name} : Sent Mail with Details")
else:
  print("Error: Could not retrieve content from S3 file.")
  send_sns_notification(None)
  logger.info(f"{app_name} : Sent Success Mail ")
