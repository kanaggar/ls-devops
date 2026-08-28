from fastapi import APIRouter, Query
import boto3
from botocore.exceptions import ClientError
import logging
from core.events import global_configs
from core.errors import GenericException
from utils.constant import MESSAGES, S3WorkflowSessionRootFolder


router = APIRouter()

@router.get("/workflows/get-resource", name="get-resource")
async def get_resource(
    department: str = Query(..., description="Department"),
    userId: str = Query(..., description="User ID"),
    sessionId: str = Query(..., description="Session ID"),
    taskId: str = Query(..., description="Task ID"),
    scope: str = Query(..., description="Scope")
):
    global_config_container = global_configs["global_config_container"]
    file_prefix = f"{S3WorkflowSessionRootFolder.WORKFLOW_SESSIONS_PATH}/{department}/{userId}/{sessionId}/{scope}/{taskId}/"

    try:
        s3_client = boto3.client(
            "s3", region_name=global_config_container.app_config.REGION
        )

        response = s3_client.list_objects_v2(
            Bucket=global_config_container.app_config.DOCUMENT_BUCKET,
            Prefix=file_prefix
        )

        files = []
        if 'Contents' in response:
            for obj in response['Contents']:
                if not obj['Key'].endswith('/'):
                    files.append({
                        "FileName": obj['Key'].split('/')[-1],
                        "FilePath": obj['Key'],
                        "Size": obj['Size']
                    })

        return {"files": files}

    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        if error_code == "ExpiredToken":
            raise GenericException(message=MESSAGES["EXPIRED_TOKEN_ERROR"], status_code=401) from e
        elif error_code == "AccessDenied":
            raise GenericException(message=MESSAGES["ACCESS_DENIED_ERROR"], status_code=403) from e
        else:
            logging.error(f"ClientError in /workflows/get-resource: {str(e)}")
            raise GenericException(message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500) from e

    except Exception as e:
        logging.error(f"Exception in /workflows/get-resource: {str(e)}")
        raise GenericException(message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500) from e