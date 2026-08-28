from fastapi import APIRouter, Path, Response
from  core.errors import (
    GenericException,
    InvalidUUIDException
)
from core.events import global_configs
from utils.constant import MESSAGES
from utils.uuid_validation import is_valid_uuid
from botocore.exceptions import ClientError
import logging


router = APIRouter()

@router.delete(
    '/workflows/agent/{agent_id}',
    name='delete-agent',
)
async def delete_agent(response : Response,agent_id : str = Path(...)):
    try:
        if not is_valid_uuid(agent_id):
            raise ValueError()
        global_config = global_configs.get("global_config_container")
        agents = global_config.factory.create_workflows_service()
        result = agents.delete_agent(global_config.app_config.DEFAULT_GROUP, agent_id)
        if result is not None:
            response.status_code = 200
            return {"message" : MESSAGES["AGENT_DELETED"]}
        else:
            response.status_code = 500
            return ({"error": MESSAGES["AGENT_DELETE_ERROR"]})
    except ValueError as e:
        logging.error(f"Invalid UUID error: {e}")
        raise InvalidUUIDException(message=MESSAGES["INVALID_UUID"], status_code=422) from e
    
    except ClientError as e:
        logging.error(f"ClientError in  /workflows/agent: {str(e)}")
        raise GenericException(
            message=MESSAGES["DYNAMODB_CLIENT_ERROR"] + str(e), status_code=500
        ) from e
    
    except Exception as e:
        logging.error(f"Exception in  /workflows/agent: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e