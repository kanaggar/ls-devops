from fastapi import APIRouter, BackgroundTasks, Response
from models.knowledge_base import CreateKBRequestBody
from botocore.exceptions import ClientError
from opensearchpy.exceptions import AuthorizationException, ConnectionError, NotFoundError
from core.errors import (
    GenericException
)
from utils.constant import MESSAGES , ROUTER_DESCRIPTION
from core.events import global_configs
from loguru import logger

router = APIRouter()

@router.post(
    '/maia/knowledge-base',
    name='Create knowledge base',
    description= ROUTER_DESCRIPTION["CREATE_KNOWLEDGE_BASE_DESC"]
)
async def create_knowledge_base(request : CreateKBRequestBody , response: Response, background_task : BackgroundTasks):
    try:
        global_config = global_configs.get("global_config_container")
        is_session_updated = global_config.factory.create_file_uploads_repository().update_session_status(request.sessionId , "in-progress")
        if is_session_updated is None:
            response.status_code = 500
            return{"message":"Error occurred while updating the upload records table"}
        
        knowledge_base_repository = global_config.factory.create_knowledge_base_repository()
        knowledge_base_service = global_config.factory.create_knowledge_base_service(knowledge_base_repository)
            
        if request.category == "in-session":
            background_task.add_task(knowledge_base_service.process_single_doc, request.sessionId, request.userId, request.group, request.references , global_config)
        else:       
            background_task.add_task(knowledge_base_service.create,request, global_config)

        response.status_code = 200
        return ({"message" : "queued"})
    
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