from fastapi import APIRouter, Path, Query, Response
from core.errors import GenericException, InvalidUUIDException
from botocore.exceptions import ClientError
from core.events import global_configs
from utils.constant import MESSAGES, Entities
from utils.uuid_validation import is_valid_uuid
import logging


router = APIRouter()


@router.get(
    "/workflows/tool/{tool_id}",
    name="get-tool-by-id",
)
async def get_tool_by_id(response: Response, tool_id: str = Path(...)):
    try:
        if not is_valid_uuid(tool_id):
            raise ValueError()
        global_config = global_configs.get("global_config_container")
        tools = global_config.factory.create_workflows_service()
        tool_details = tools.get_item(
            Entities.GROUP,
            global_config.app_config.DEFAULT_GROUP,
            Entities.TOOL,
            tool_id,
        )
        if tool_details:
            response.status_code = 200
            return {"message": MESSAGES["TOOL_FETCHED"], "data": tool_details}
        else:
            response.status_code = 404
            return {"message": f"{MESSAGES['TOOL_NOT_FOUND']} : {tool_id}"}

    except ValueError as e:
        logging.error(f"Invalid UUID error: {e}")
        raise InvalidUUIDException(
            message=MESSAGES["INVALID_UUID"], status_code=422
        ) from e
    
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
