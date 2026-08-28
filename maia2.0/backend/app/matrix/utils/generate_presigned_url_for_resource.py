import boto3
from botocore.config import Config as Signature


def generate_presigned_url_for_resource(file_path, region, bucket):
    """
    Generates a presigned URL with ClientMethod: get_object, for a particular s3 resource.
    
    This presigned URL can then be used by the frontend to display the resource
    (for eg: an image)
    """
    s3_client = boto3.client(
                "s3",
                region_name=region,
                config=Signature(signature_version="s3v4")
            )
    resource_url = s3_client.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": bucket,
                    "Key": file_path,
                },
                ExpiresIn=60*5
            )
            
    return resource_url
