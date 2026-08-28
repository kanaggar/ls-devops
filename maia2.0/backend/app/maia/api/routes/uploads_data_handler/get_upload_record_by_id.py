from fastapi import APIRouter, Path , Response
from utils.uuid_validation import is_valid_uuid
from core.errors import (
    GenericException,
    InvalidUUIDException
)
from utils.constant import MESSAGES, ROUTER_DESCRIPTION
from core.events import global_configs
from loguru import logger

router = APIRouter()

@router.get(
    '/maia/sessions/{id}',
    name='Get session by id',
    description=ROUTER_DESCRIPTION["GET_UPLOAD_RECORD_DESC"]
)
async def get_upload_record_by_id(response : Response ,id : str = Path(...)):    
    try:
        if not is_valid_uuid(id):
            raise ValueError()
        global_config = global_configs.get("global_config_container")
        result = global_config.factory.create_file_uploads_repository().get_session_by_id(id)
        if result is None:
            response.status_code = 500
            logger.error("Error occurred during retrieval of session record") 
            return{"message" : "Error occurred during retrieval of session record"}
        response.status_code = 200
        logger.info("Session record retrieved successfully") 
        return ({"data" : result})
    
    except ValueError as e:
        logger.error(f"Invalid UUID error: {e}")
        raise InvalidUUIDException(message=MESSAGES["INVALID_UUID"], status_code=422) from e    
    except Exception as e:
        logger.error(f"Exception in /maia/create-upload-record: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e