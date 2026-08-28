from fastapi import APIRouter, Response
from models.agent import AddAgentsRequestBody
from core.errors import GenericException
from utils.constant import MESSAGES
from core.events import global_configs
from botocore.exceptions import ClientError
import logging


router = APIRouter()


@router.post(
    "/workflows/agent",
    name="create-agent",
)
async def create_agent(response: Response, request: AddAgentsRequestBody):
    try:
        global_config = global_configs.get("global_config_container")
        agents = global_config.factory.create_workflows_service()
        group = request.group

        agent_id = agents.create_agent(group, **request.dict(exclude={"group"}))

        if agent_id:
            response.status_code = 201
            return {"message": MESSAGES["AGENT_CREATED"], "data": agent_id}
        else:
            response.status_code = 500
            return {"error": MESSAGES["AGENT_CREATE_ERROR"]}

    except ClientError as e:
        logging.error(f"ClientError in /workflows/agent: {str(e)}")
        raise GenericException(
            message=MESSAGES["DYNAMODB_CLIENT_ERROR"] + str(e), status_code=500
        ) from e

    except Exception as e:
        logging.error(f"Exception in /tool: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e
