from fastapi import APIRouter , Response
from models.upload_record import UploadDetailsRequestBody
from core.errors import (
    GenericException
)
from utils.constant import MESSAGES, ROUTER_DESCRIPTION
from core.events import global_configs
from loguru import logger

router = APIRouter()

@router.post(
    '/maia/sessions',
    name='Create upload session',
    description=ROUTER_DESCRIPTION["CREATE_UPLOAD_RECORD_DESC"]
)
async def create_upload_record(request : UploadDetailsRequestBody , response : Response):
    try:
        global_config = global_configs.get("global_config_container")
        result = global_config.factory.create_file_uploads_repository().create_session_record(request.department,request.category,request.group,request.references)
        if result is None:
            response.status_code = 500
            logger.error("Error occurred during creation of session record")
            return{"message" : "Error occurred during creation of session record"}
        response.status_code = 200
        logger.info("Session record created successfully")
        return ({"id" : result ,"message" : "Session details created successfully"})
        
    except Exception as e:
        logger.error(f"Exception in /maia/create-upload-record: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e