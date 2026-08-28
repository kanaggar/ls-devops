from fastapi import APIRouter, Body, Path, Response
from core.errors import GenericException, InvalidUUIDException
from models.agent import UpdateAgentRequestBody
from core.events import global_configs
from utils.constant import MESSAGES
from utils.uuid_validation import is_valid_uuid
from botocore.exceptions import ClientError

import logging


router = APIRouter()


@router.put(
    "/workflows/agent/{agent_id}",
    name="update-agent",
)
async def update_agent(
    response: Response,
    agent_id: str = Path(...),
    request: UpdateAgentRequestBody = Body(...),
):
    try:
        if not is_valid_uuid(agent_id):
            raise ValueError()
        global_config = global_configs.get("global_config_container")
        agents = global_config.factory.create_workflows_service()
        group = request.group

        agent_id = agents.update_agent(
            group, agent_id, **request.dict(exclude={"group"})
        )
        if agent_id:
            response.status_code = 200
            return {"message": MESSAGES["AGENT_UPDATED"], "data": agent_id}
        else:
            response.status_code = 500
            return {"error": MESSAGES["AGENT_UPDATE_ERROR"]}

    except ValueError as e:
        logging.error(f"Invalid UUID error: {e}")
        raise InvalidUUIDException(
            message=MESSAGES["INVALID_UUID"], status_code=422
        ) from e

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
