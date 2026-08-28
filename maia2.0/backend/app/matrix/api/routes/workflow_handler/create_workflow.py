from fastapi import APIRouter, Body
from fastapi.responses import Response
from models.workflow import AddWorkflowRequestBody
from core.errors import GenericException
from botocore.exceptions import ClientError
from utils.constant import MESSAGES
from core.events import global_configs

import logging


router = APIRouter()


@router.post("/workflows/workflow", name="create-workflow")
async def create_workflow(
    response: Response, request: AddWorkflowRequestBody = Body(...)
):
    try:
        global_config = global_configs.get("global_config_container")
        workflows = global_config.factory.create_workflows_service()

        group = request.group

        workflow_id = workflows.create_workflow(
            group, **request.dict(exclude={"group"})
        )

        if workflow_id:
            response.status_code = 201
            return {"message": MESSAGES["WORKFLOW_CREATED"], "data": workflow_id}
        else:
            response.status_code = 500
            return {"error": MESSAGES["WORKFLOW_CREATE_ERROR"]}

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
