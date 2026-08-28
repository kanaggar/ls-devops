import os
import boto3
import json
from botocore.exceptions import ClientError
import logging
from core.events import global_configs
 
def read_json_from_s3(file_path):
    """
    Read JSON file from S3 bucket and folder.
 
    """
    # Initialize S3 client
    try:
        s3 = boto3.client("s3")
        global_config= global_configs.get("global_config_container")
        response = s3.get_object(Bucket=global_config.app_config.DOCUMENT_BUCKET, Key=file_path)
        json_data = json.loads(response['Body'].read().decode('utf-8'))
        return json_data
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'NoSuchKey':
            logging.error("File not found in S3.")
        elif error_code == 'ExpiredToken':
            logging.error("Token expired. Renew token and try again.")
        elif error_code == 'InvalidToken':
            logging.error("Invalid token. Check your credentials.")
        else:
            logging.error("An error occurred:", e)
        return None
    except Exception as e:
        logging.error(str(e))
        return None