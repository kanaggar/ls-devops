from typing import Optional
from fastapi import APIRouter, Path, Query
from fastapi.responses import Response
from core.errors import GenericException, InvalidUUIDException
from core.events import global_configs
from botocore.exceptions import ClientError
from utils.constant import MESSAGES, Entities
from utils.uuid_validation import is_valid_uuid
import utils.fetch_helper as fetch_helper

import logging

router = APIRouter()


@router.get(
    "/workflows/workflow/{workflow_id}",
    name="get-workflow-by-id",
)
async def get_workflow_by_id(
    response: Response, workflow_id: str = Path(...), group: str = Query(...)
):
    try:
        if not is_valid_uuid(workflow_id):
            raise ValueError()

        global_config = global_configs.get("global_config_container")
        workflow_service = global_config.factory.create_workflows_service()

        workflow_details = workflow_service.get_item(
            Entities.GROUP,
            group,
            Entities.WORKFLOW,
            workflow_id,
        )

        if workflow_details:
            tasks = workflow_details.get("tasks")
            if tasks:
                tasks_details = []
                for task in tasks:
                    # fetch task details
                    tasks_details.append(
                        await fetch_helper.fetch_item_details(
                            workflow_service,
                            Entities.GROUP,
                            group,
                            Entities.TASK,
                            task.get("id"),
                            global_config.app_config.DEFAULT_GROUP
                        )
                    )
                workflow_details["tasks"] = tasks_details
            response.status_code = 200
            return {"message": MESSAGES["WORKFLOW_FETCHED"], "data": workflow_details}
        else:
            response.status_code = 404
            return {"error": f" {MESSAGES['WORKFLOW_NOT_FOUND']}: {workflow_id}"}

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
