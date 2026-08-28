from fastapi import APIRouter, Query, Response
from opensearchpy.exceptions import AuthorizationException, ConnectionError, NotFoundError
from core.errors import (
    GenericException
)
from utils.constant import MESSAGES, ROUTER_DESCRIPTION
from core.events import global_configs
from loguru import logger
 
router = APIRouter()
 
@router.get(
    '/maia/validate-index',
    name='Validate knowledgebase index',
    description=ROUTER_DESCRIPTION["VALIDATE_INDEX_NAME_DESC"]
)
async def validate_index(response: Response, idxName: str = Query(...)):    
    try:
        global_config = global_configs.get("global_config_container")
        knowledge_base_repository = global_config.factory.create_knowledge_base_repository()
        open_search_client = global_config.factory.create_knowledge_base_service(knowledge_base_repository).open_search
        formatted_index_name= idxName.strip().lower().replace(' ', '-')
        response.status_code = 200
        if not open_search_client.indices.exists(index= formatted_index_name):
            logger.info(f"Index name {formatted_index_name} is available")
            return {'exist': False}
        else:
            logger.info(f"Index name {formatted_index_name} is not available")
            return {'exist': True}
 
    except AuthorizationException as e:
        logger.error(f"Exception in /validate-index: {str(e)}")
        raise GenericException(
            message=MESSAGES["OPEN_SEARCH_AUTHORIZATION_ERROR"] + str(e), status_code=500
        ) from e
    except ConnectionError as e:
        logger.error(f"Exception in /validate-index: {str(e)}")
        raise GenericException(
            message=MESSAGES["OPEN_SEARCH_CONNECTION_ERROR"] + str(e), status_code=500
        ) from e
    except NotFoundError as e:
        logger.error(f"Exception in /validate-index: {str(e)}")
        raise GenericException(
            message=MESSAGES["OPEN_SEARCH_INDEX_NOT_FOUND"] + str(e), status_code=500
        ) from e
    except Exception as e:
        logger.error(f"Exception in /validate-index: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e