from fastapi import APIRouter, Response
from botocore.exceptions import ClientError
from opensearchpy.exceptions import AuthorizationException, ConnectionError, NotFoundError
from core.errors import (
    GenericException
)
from models.knowledge_base import DeleteKBRequestBody
from utils.constant import MESSAGES, ROUTER_DESCRIPTION
from core.events import global_configs
from loguru import logger
 
router = APIRouter()
 
@router.delete(
    '/maia/knowledge-base',
    name='Delete knowledge base',
    description=ROUTER_DESCRIPTION["DELETE_KNOWLEDGE_BASE_DESC"]
)
async def delete_knowledge_bases(request: DeleteKBRequestBody, response: Response):    
    try:
        global_config = global_configs.get("global_config_container")
        knowledge_base_repository = global_config.factory.create_knowledge_base_repository()
        knowledge_base_service = global_config.factory.create_knowledge_base_service(knowledge_base_repository)
        is_deleted = knowledge_base_service.rollback(request.idxName, request.userId, request.sessionId, request.group, request.category)
        if is_deleted:
            response.status_code = 200
            return {'status': 'success'}
        else:
            response.status_code = 500
            return {'status': 'error'}
 
    except AuthorizationException as e:
        logger.error(f"Exception in /maia/knowledge-base: {str(e)}")
        raise GenericException(
            message=MESSAGES["OPEN_SEARCH_AUTHORIZATION_ERROR"] + str(e), status_code=500
        ) from e
    except ConnectionError as e:
        logger.error(f"Exception in /maia/knowledge-base: {str(e)}")
        raise GenericException(
            message=MESSAGES["OPEN_SEARCH_CONNECTION_ERROR"] + str(e), status_code=500
        ) from e
    except NotFoundError as e:
        logger.error(f"Exception in /maia/knowledge-base: {str(e)}")
        raise GenericException(
            message=MESSAGES["OPEN_SEARCH_INDEX_NOT_FOUND"] + str(e), status_code=500
        ) from e
    except ClientError as e:
        logger.error(f"Exception in /maia/knowledge-base: {str(e)}")
        if e.response['Error']['Code'] == 'ExpiredToken':
            raise GenericException(
                message=MESSAGES["EXPIRED_TOKEN_ERROR"],
                status_code=401
            ) from e
        if e.response['Error']['Code'] == 'AccessDenied':
            raise GenericException(
                message=MESSAGES["ACCESS_DENIED_ERROR"],
                status_code=403
            ) from e
    except Exception as e:
        logger.error(f"Exception in /maia/knowledge-base: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e