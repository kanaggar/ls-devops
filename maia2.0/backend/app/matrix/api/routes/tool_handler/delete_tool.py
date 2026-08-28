from fastapi import APIRouter, Path
from fastapi.responses import Response
from core.errors import GenericException, InvalidUUIDException
from core.events import global_configs
from utils.constant import MESSAGES
from botocore.exceptions import ClientError
from utils.uuid_validation import is_valid_uuid
import logging


router = APIRouter()


@router.delete(
    "/workflows/tool/{tool_id}",
    name="delete-tool",
)
async def delete_tool(response: Response, tool_id: str = Path(...)):
    try:
        if not is_valid_uuid(tool_id):
            raise ValueError()
        global_config = global_configs.get("global_config_container")
        tools = global_config.factory.create_workflows_service()
        result = tools.delete_tool(global_config.app_config.DEFAULT_GROUP, tool_id)

        if result == True:
            response.status_code = 200
            return {"message": MESSAGES["TOOL_DELETED"]}
        elif isinstance(result, str):
            # return error stating that tool has be referenced in other tool in context
            response.status_code = 422
            return {"message": result}
        else:
            response.status_code = 500
            return {"error": MESSAGES["TOOL_DELETE_ERROR"]}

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
