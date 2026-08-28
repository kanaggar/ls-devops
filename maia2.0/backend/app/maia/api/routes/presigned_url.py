from fastapi import APIRouter, Body , Response
from loguru import logger
from botocore.exceptions import ClientError
from core.errors import GenericException
from models.presigned_url import KBSignedUrlRequestBody
from utils.constant import MESSAGES, ROUTER_DESCRIPTION
from utils.index_name_formatter import index_formatter
from utils.presigned_url import pre_signed_url_generator
from core.events import global_configs
import boto3
import os
from botocore.config import Config as Signature
from BusinessLogic.Constants import S3Paths

router = APIRouter()

@router.post(
    '/maia/presigned-url',
    name='Generate presigned url',
    description=ROUTER_DESCRIPTION["PRE_SIGNED_URL_DESC"]
)
async def generate_presigned_url(response : Response , request: KBSignedUrlRequestBody = Body(...)):
    try:
        config = global_configs["global_config_container"]
        s3_config = Signature(signature_version='s3v4')
        session = boto3.Session()
        s3_client = session.client('s3', region_name=config.app_config.REGION , config = s3_config)

        if request.category == "knowledge-base" and request.knowledgeBaseName:
            formatted_index_name = index_formatter(request.knowledgeBaseName)
            file_path = S3Paths.CHAT_KB + f"{request.group}/{formatted_index_name}/{request.fileName}"
        elif request.category == "in-session":
            file_path = S3Paths.CHAT_IN_SESSION + f"{request.userId}/{request.sessionId}/{request.fileName}"
        else:
            response.status_code = 500
            return {"message": "Error occurred during generating presigned url"}
        
        presigned_url = pre_signed_url_generator(s3_client, config.app_config.DOCUMENT_BUCKET, file_path, request.contentType, request.scope)
        logger.info("Presigned URL generated")
        return {"presigned_url": presigned_url, "path": os.path.dirname(file_path)}

    except ClientError as e:
        if e.response['Error']['Code'] == 'ExpiredToken':
            logger.error(f"Exception in /maia/generate-presigned-url: "+ MESSAGES["EXPIRED_TOKEN_ERROR"])
            raise GenericException(
                message=MESSAGES["EXPIRED_TOKEN_ERROR"],
                status_code=401
            ) from e
        if e.response['Error']['Code'] == 'AccessDenied':
            logger.error(f"Exception in /maia/generate-presigned-url: "+ MESSAGES["ACCESS_DENIED_ERROR"])
            raise GenericException(
                message=MESSAGES["ACCESS_DENIED_ERROR"],
                status_code=403
            ) from e
    except Exception as e:
        logger.error(f"Exception in /maia/generate-presigned-url: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e