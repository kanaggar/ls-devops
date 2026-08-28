from fastapi import APIRouter, Body
from fastapi.responses import Response
from core.events import global_configs
from core.errors import GenericException
from botocore.exceptions import ClientError
from models.tools import AddToolsRequestBody
from utils.constant import MESSAGES
import logging


router = APIRouter()


@router.post(
    "/workflows/tool",
    name="create-tool",
)
async def create_tools(response: Response, request: AddToolsRequestBody = Body(...)):
    try:
        global_config = global_configs.get("global_config_container")
        tools = global_config.factory.create_workflows_service()
        tool_id = tools.create_tool(global_config.app_config.DEFAULT_GROUP, **request.dict())
        if tool_id:
            response.status_code = 201
            return {"message": MESSAGES["TOOL_CREATED"], "data": tool_id}
        else:
            response.status_code = 500
            return {"error": MESSAGES["TOOL_CREATE_ERROR"]}
        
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
