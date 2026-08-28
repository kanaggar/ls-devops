from fastapi import APIRouter, Query, Response
from core.errors import (
    GenericException
)
from utils.constant import MESSAGES, ROUTER_DESCRIPTION
from core.events import global_configs
from loguru import logger
from BusinessLogic.Constants import S3Paths
 
router = APIRouter()
 
@router.get(
    '/maia/get_kb_files_list',
    name='Get knowledge base files list',
    description=ROUTER_DESCRIPTION["GET_KB_FILES_LIST_DESC"]
)
 
async def get_kb_files_list(response: Response, group : str = Query(...), idx: str = Query(...)):
    try:
        global_config = global_configs.get("global_config_container")
        knowledge_base_repository = global_config.factory.create_knowledge_base_repository()
        filtered_files_list = global_config.factory.create_knowledge_base_service(knowledge_base_repository).retrieve_document_names(f"{S3Paths.CHAT_KB}{group}/{idx}/")
        response.status_code = 200
        if filtered_files_list:
            return filtered_files_list
        else:
            logger.info('Empty File list for the knowledge base')
 
    except Exception as e:
        logger.error(f"Exception in File list for the knowledge base: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e