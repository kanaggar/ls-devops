from fastapi import APIRouter, Body, Path
from fastapi.responses import Response
from core.errors import GenericException, InvalidUUIDException
from models.tools import UpdateToolsRequestBody
from botocore.exceptions import ClientError
from utils.constant import MESSAGES
from utils.uuid_validation import is_valid_uuid
import logging
from core.events import global_configs

router = APIRouter()

@router.put(
    '/workflows/tool/{tool_id}',
    name='update-tool-by-id',
)
async def update_tool_by_id(response : Response,tool_id : str = Path(...) , request :UpdateToolsRequestBody = Body(...)):
    try:
        if not is_valid_uuid(tool_id):
            raise ValueError()
        global_config = global_configs.get("global_config_container")
        tools = global_config.factory.create_workflows_service()
        tool_id = tools.update_tool(global_config.app_config.DEFAULT_GROUP, tool_id, **request.dict())
        if tool_id:
            response.status_code = 200
            return {"message":MESSAGES['TOOL_UPDATED'],"data": tool_id}
        else:
            response.status_code = 500
            return ({"error": MESSAGES["TOOL_UPDATE_ERROR"]})
        
    except ValueError as e:
        logging.error(f"Invalid UUID error: {e}")
        raise InvalidUUIDException(message=MESSAGES["INVALID_UUID"], status_code=422) from e     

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