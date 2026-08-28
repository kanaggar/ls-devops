from fastapi import APIRouter, Path
from fastapi.responses import Response
from core.errors import GenericException, InvalidUUIDException
from core.events import global_configs
from botocore.exceptions import ClientError
from utils.constant import MESSAGES
from utils.uuid_validation import is_valid_uuid
import logging


router = APIRouter()


@router.delete(
    "/workflows/task/{task_id}",
    name="delete-task",
)
async def delete_task(response: Response, task_id: str = Path(...)):
    try:
        if not is_valid_uuid(task_id):
            raise ValueError()

        global_config = global_configs.get("global_config_container")
        task_service = global_config.factory.create_workflows_service()
        task_deleted = task_service.delete_task(
            global_config.app_config.DEFAULT_GROUP, task_id
        )
        if task_deleted == True:
            response.status_code = 200
            return {"message": MESSAGES["TASK_DELETED"]}
        elif isinstance(task_deleted, str):
            # return error stating that task has be referenced in other task in context
            response.status_code = 422
            return {"message": task_deleted}
        else:
            response.status_code = 500
            return {"error": MESSAGES["TASK_DELETE_ERROR"]}

    except ValueError as e:
        logging.error(f"Invalid UUID error: {e}")
        raise InvalidUUIDException(
            message=MESSAGES["INVALID_UUID"], status_code=422
        ) from e

    except ClientError as e:
        logging.error(f"ClientError in /workflows/tasks: {str(e)}")
        raise GenericException(
            message=MESSAGES["DYNAMODB_CLIENT_ERROR"] + str(e), status_code=500
        ) from e

    except Exception as e:
        logging.error(f"Exception in /workflows/tasks: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e
