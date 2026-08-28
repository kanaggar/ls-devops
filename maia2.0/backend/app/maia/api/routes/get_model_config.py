from fastapi import APIRouter, Path , Response
from core.errors import (
    GenericException
)
from loguru import logger
from utils.constant import MESSAGES, ROUTER_DESCRIPTION
from core.events import global_configs

router = APIRouter()

@router.get(
    '/maia/model-configs',
    name='Get model configs',
    description=ROUTER_DESCRIPTION["GET_MODEL_CONFIG_DESC"]
)
async def get_upload_record_by_id(response : Response):
    try:
        global_config = global_configs.get("global_config_container")
        if global_config.model_configs_list:
            response.status_code = 200
            logger.info("Model configs fetched successfully") 
            return {'data' : global_config.model_configs_list}
        logger.error("Something went wrong while fetching model configs") 
        return ({"message" : "something went wrong while fetching model configs"})
     
    except Exception as e:
        logger.error(f"Exception in /maia/create-upload-record: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e