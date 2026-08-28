from fastapi import APIRouter, Path,Query
from fastapi.responses import Response
from core.errors import GenericException, InvalidUUIDException
from botocore.exceptions import ClientError
from utils.constant import MESSAGES, Entities
from utils.uuid_validation import is_valid_uuid
import logging
from core.events import global_configs
import utils.fetch_helper as fetch_helper

router = APIRouter()


@router.get(
    "/workflows/task/{task_id}",
    name="get-task-by-id",
)
async def get_task_by_id(
    response: Response,
    task_id: str = Path(...),
    group : str = Query(...)
):
    try:
        if not is_valid_uuid(task_id):
            raise ValueError()

        global_config = global_configs.get("global_config_container")
        task_service = global_config.factory.create_workflows_service()

        # fetch task details
        task_details = await fetch_helper.fetch_item_details(
            task_service,
            Entities.GROUP,
            group,
            Entities.TASK,
            task_id,
            global_config.app_config.DEFAULT_GROUP
        )

        if task_details:
            response.status_code = 200
            return {"message": MESSAGES["TASK_FETCHED"], "data": task_details}
        else:
            response.status_code = 404
            return {"error": f"{MESSAGES['TASK_NOT_FOUND']}: {task_id}"}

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
