from fastapi import APIRouter
from fastapi import APIRouter
import boto3
from botocore.exceptions import ClientError
import os
import logging
from core.events import global_configs
from core.errors import GenericException
from models.signed_url import MatrixSignedUrlRequestBody
from utils.constant import MESSAGES, S3WorkflowSessionRootFolder, S3WorkflowSessionScope
from botocore.config import Config as Signature

router = APIRouter()


@router.post("/workflows/generate-presigned-url", name="get-workflow-by-id")
async def generate_presigned_url(request_body: MatrixSignedUrlRequestBody):
    global_config = global_configs["global_config_container"]
    s3_config = Signature(signature_version="s3v4")
    file_path = f"{S3WorkflowSessionRootFolder.WORKFLOW_SESSIONS_PATH}/{request_body.department}/{request_body.userId}/{request_body.sessionId}/{S3WorkflowSessionScope.INPUT}/{request_body.taskId}/{request_body.fileName}"
    try:
        session = boto3.Session()
        s3_client = session.client(
            "s3", region_name=global_config.app_config.REGION, config=s3_config
        )
        presigned_url = s3_client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": global_config.app_config.DOCUMENT_BUCKET,
                "Key": file_path,
                "ContentType": request_body.fileType,
            },
            ExpiresIn=3600,
        )
        return {"presigned_url": presigned_url, "file_path": file_path}

    except ClientError as e:
        if e.response["Error"]["Code"] == "ExpiredToken":
            raise GenericException(
                message=MESSAGES["EXPIRED_TOKEN_ERROR"], status_code=401
            ) from e
        if e.response["Error"]["Code"] == "AccessDenied":
            raise GenericException(
                message=MESSAGES["ACCESS_DENIED_ERROR"], status_code=403
            ) from e
    except Exception as e:
        logging.error(f"Exception in /tool: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e
