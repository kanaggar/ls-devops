from fastapi import APIRouter, Body, Path, Response
from models.workflow import UpdateWorkflowRequestBody
from core.events import global_configs
from core.errors import GenericException, InvalidUUIDException
from utils.constant import MESSAGES
import logging
from botocore.exceptions import ClientError
from utils.uuid_validation import is_valid_uuid

router = APIRouter()


@router.put(
    "/workflows/workflow/{workflow_id}",
    name="update-workflow",
)
async def update_workflow(
    response: Response,
    workflow_id: str = Path(...),
    request: UpdateWorkflowRequestBody = Body(...),
):
    try:
        if not is_valid_uuid(workflow_id):
            raise ValueError()

        global_config = global_configs.get("global_config_container")
        workflows = global_config.factory.create_workflows_service()
        group = request.group

        workflow_updated = workflows.update_workflow(
            group, workflow_id, **request.dict(exclude={"group"})
        )

        if workflow_updated:
            response.status_code = 200
            return {"message": MESSAGES["WORKFLOW_UPDATED"], "data": workflow_id}
        else:
            response.status_code = 500
            return {"error": MESSAGES["WORKFLOW_UPDATE_ERROR"]}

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
