from fastapi import APIRouter, Body, Path
from fastapi.responses import Response
from  core.errors import (
    GenericException,
    InvalidUUIDException
)
from models.task import TaskUpdateRequestBody
from botocore.exceptions import ClientError
from core.events import global_configs
from utils.constant import MESSAGES
from utils.uuid_validation import is_valid_uuid
import logging


router = APIRouter()


@router.put(
    '/workflows/task/{task_id}',
    name='update-task',
)
async def update_task(response : Response,task_id: str = Path(...) , request : TaskUpdateRequestBody = Body(...)):
    try:
        if not is_valid_uuid(task_id):
            raise ValueError()
        
        global_config = global_configs.get("global_config_container")
        tasks = global_config.factory.create_workflows_service()
        group = request.group
        
        task_updated = tasks.update_task(group, task_id, **request.dict(exclude={"group"}))

        if task_updated:
            response.status_code = 200
            return {"message":MESSAGES['TASK_UPDATED'],"data":task_updated}
        else:
            response.status_code = 500
            return ({"error": MESSAGES["TASK_UPDATE_ERROR"]})
        
    except ValueError as e:
        logging.error(f"Invalid UUID error: {e}")
        raise InvalidUUIDException(message=MESSAGES["INVALID_UUID"], status_code=422) from e   
    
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
    
