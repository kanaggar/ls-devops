from fastapi import APIRouter, Query
from fastapi.responses import Response
from core.errors import GenericException
from core.events import global_configs
from utils.constant import MESSAGES, SortKeyPrefixes
from botocore.exceptions import ClientError
import logging


router = APIRouter()


@router.get(
    "/workflows/tools",
    name="get-all-tools",
)
async def get_all_tools(response: Response):
    try:
        global_config = global_configs.get("global_config_container")
        tools = global_config.factory.create_workflows_service()
        all_tool_details = tools.find_all_items(
            [global_config.app_config.DEFAULT_GROUP], SortKeyPrefixes.TOOL_SK_PREFIX
        )
        if all_tool_details:
            response.status_code = 200
            return {"message": MESSAGES["ALL_TOOLS_FETCHED"], "data": all_tool_details}
        else:
            response.status_code = 200
            return {"message": MESSAGES["NO_TOOLS_CREATED"], "data": []}

    except ClientError as e:
        logging.error(f"ClientError in /workflows/tools: {str(e)}")
        raise GenericException(
            message=MESSAGES["DYNAMODB_CLIENT_ERROR"] + str(e), status_code=500
        ) from e 
    
    except Exception as e:
        logging.error(f"Exception in /workflows/tools: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e
