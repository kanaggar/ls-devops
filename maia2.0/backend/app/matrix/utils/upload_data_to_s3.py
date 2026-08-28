import json
import boto3
 
 
def upload_json_to_s3(json_data, output_file_path: str , config):
    global_config= config
 
    if isinstance(json_data, dict):
        json_data = json.dumps(json_data)
 
    s3 = boto3.client("s3")
 
    s3.put_object(
        Bucket=global_config.DOCUMENT_BUCKET,
        Key=output_file_path,
        Body=json_data.encode('utf-8')
    )