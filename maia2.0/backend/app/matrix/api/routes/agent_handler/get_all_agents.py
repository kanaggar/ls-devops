from typing import Optional
from fastapi import APIRouter, Query, Response
from core.errors import GenericException
from core.events import global_configs
from utils.constant import MESSAGES, SortKeyPrefixes
import logging
from botocore.exceptions import ClientError


router = APIRouter()


@router.get(
    "/workflows/agents",
    name="get-all-agents",
)
async def get_all_agents(response: Response, group: str = Query(...)):
    try:
        global_config = global_configs.get("global_config_container")
        agents = global_config.factory.create_workflows_service()

        if group:
            groupList = group.split(",")

        all_agent_details = agents.find_all_items(
            groupList, SortKeyPrefixes.AGENT_SK_PREFIX
        )
        if all_agent_details:
            response.status_code = 200
            return {
                "message": MESSAGES["ALL_AGENTS_FETCHED"],
                "data": all_agent_details,
            }
        else:
            response.status_code = 200
            return {"message": MESSAGES["NO_AGENTS_CREATED"], "data": []}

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
