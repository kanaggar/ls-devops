from fastapi import APIRouter, Body
from fastapi.responses import Response
import logging
from core.errors import GenericException
from models.task import AddTaskRequestBody
from botocore.exceptions import ClientError
from core.events import global_configs
from utils.constant import MESSAGES
import logging


router = APIRouter()


@router.post(
    "/workflows/task",
    name="create-task",
)
async def create_task(response: Response, request: AddTaskRequestBody = Body(...)):
    try:
        global_config = global_configs.get("global_config_container")
        task_service = global_config.factory.create_workflows_service()        
        group = request.group
        
        task_id = task_service.create_task(
            group, **request.dict(exclude={"group"})
        )

        if task_id:
            response.status_code = 201
            return {"message": MESSAGES["TASK_CREATED"], "data": task_id}
        else:
            response.status_code = 500
            return {"error": MESSAGES["TASK_CREATE_ERROR"]}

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
