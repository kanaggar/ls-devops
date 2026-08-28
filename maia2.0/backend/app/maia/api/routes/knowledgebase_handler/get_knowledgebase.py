from fastapi import APIRouter, Query, Response
from core.errors import (
    GenericException
)
from utils.constant import MESSAGES, ROUTER_DESCRIPTION
from core.events import global_configs
from loguru import logger
 
router = APIRouter()
 
@router.get(
    '/maia/knowledge-base',
    name='Get knowledge bases',
    description=ROUTER_DESCRIPTION["GET_KB_LIST_DESC"]
)
 
async def get_knowledge_bases(response: Response, groups : str = Query(...)):
    try:
        global_config = global_configs.get("global_config_container")
        filtered_knowledge_bases = global_config.factory.create_knowledge_base_repository().get_knowledge_bases(groups)
        response.status_code = 200
        if filtered_knowledge_bases:
            return filtered_knowledge_bases
        else:
            logger.info('Empty Knowledge-Base')
            return []
 
    except Exception as e:
        logger.error(f"Exception in /knowledge-base: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e