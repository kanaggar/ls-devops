from fastapi import APIRouter, Path, Response
from core.errors import GenericException, InvalidUUIDException
from core.events import global_configs
from botocore.exceptions import ClientError

from utils.constant import MESSAGES
from utils.uuid_validation import is_valid_uuid
import logging


router = APIRouter()


@router.delete(
    "/workflows/workflow/{workflow_id}",
    name="delete-workflow",
)
async def delete_workflow(response: Response, workflow_id: str = Path(...)):
    try:
        if not is_valid_uuid(workflow_id):
            raise ValueError()

        global_config = global_configs.get("global_config_container")
        workflows = global_config.factory.create_workflows_service()
        workflow_deleted = workflows.delete_workflow(
            global_config.app_config.DEFAULT_GROUP, workflow_id
        )

        if workflow_deleted == True:
            response.status_code = 200
            return {"message": MESSAGES["WORKFLOW_DELETED"]}
        elif isinstance(workflow_deleted, str):
            # return error stating that task has be referenced in other task in context
            response.status_code = 422
            return {"message": workflow_deleted}
        else:
            response.status_code = 500
            return {"error": MESSAGES["WORKFLOW_DELETE_ERROR"]}

    except ValueError as e:
        logging.error(f"Invalid UUID error: {e}")
        raise InvalidUUIDException(
            message=MESSAGES["INVALID_UUID"], status_code=422
        ) from e

    except ClientError as e:
        logging.error(f"ClientError in /workflows/workflow: {str(e)}")
        raise GenericException(
            message=MESSAGES["DYNAMODB_CLIENT_ERROR"] + str(e), status_code=500
        ) from e

    except Exception as e:
        logging.error(f"Exception in /workflows/workflow: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e
