from fastapi import APIRouter
from fastapi import APIRouter
import boto3
from botocore.exceptions import ClientError
import logging
from core.events import global_configs
from core.errors import GenericException
from models.signed_url import S3ResourceRequest
from utils.constant import MESSAGES, S3WorkflowSessionRootFolder

router = APIRouter()

@router.delete("/workflows/delete-resource", name="delete-resource")
async def delete_resource(request: S3ResourceRequest):
    global_config_container = global_configs["global_config_container"]
    if request.fileName:
        file_path = f"{S3WorkflowSessionRootFolder.WORKFLOW_SESSIONS_PATH}/{request.department}/{request.userId}/{request.sessionId}/{request.scope}/{request.taskId}/{request.fileName}"
    else:
        file_path = f"{S3WorkflowSessionRootFolder.WORKFLOW_SESSIONS_PATH}/{request.department}/{request.userId}/{request.sessionId}/{request.scope}"
    try:
        s3_client = boto3.client(
            "s3", region_name=global_config_container.app_config.REGION
        )
        s3_client.delete_object(Bucket=global_config_container.app_config.DOCUMENT_BUCKET, Key=file_path)
        return {"message": "File deleted successfully"}

    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        if error_code == "ExpiredToken":
            raise GenericException(message=MESSAGES["EXPIRED_TOKEN_ERROR"], status_code=401) from e
        elif error_code == "AccessDenied":
            raise GenericException(message=MESSAGES["ACCESS_DENIED_ERROR"], status_code=403) from e
        else:
            logging.error(f"ClientError in /workflows/delete-input-file: {str(e)}")
            raise GenericException(message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500) from e

    except Exception as e:
        logging.error(f"Exception in /workflows/delete-input-file: {str(e)}")
        raise GenericException(message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500) from e