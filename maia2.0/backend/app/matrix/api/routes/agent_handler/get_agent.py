from typing import Optional
from fastapi import APIRouter, Path, Query, Response
from core.errors import GenericException, InvalidUUIDException
from utils.constant import MESSAGES, Entities
from utils.uuid_validation import is_valid_uuid
import logging
from core.events import global_configs
from botocore.exceptions import ClientError

router = APIRouter()


@router.get(
    "/workflows/agent/{agent_id}",
    name="get-agent",
)
async def get_agent(
    response: Response, agent_id: str = Path(...), group: str = Query(...)
):
    try:
        if not is_valid_uuid(agent_id):
            raise ValueError()
        global_config = global_configs.get("global_config_container")
        agents = global_config.factory.create_workflows_service()

        agent_details = agents.get_item(
            Entities.GROUP,
            group,
            Entities.AGENT,
            agent_id,
        )

        if agent_details:
            response.status_code = 200
            return {"message": MESSAGES["AGENT_FETCHED"], "data": agent_details}
        else:
            response.status_code = 404
            return {"message": f" {MESSAGES['AGENT_NOT_FOUND']}: {agent_id}"}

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
