from core.events import global_configs
from fastapi import APIRouter, Query
from fastapi.responses import Response
from core.errors import GenericException
from botocore.exceptions import ClientError
from utils.constant import MESSAGES, SortKeyPrefixes, Entities
import logging
import utils.fetch_helper as fetch_helper

router = APIRouter()


@router.get(
    "/workflows/workflows",
    name="get-all-workflows",
)
async def get_all_workflows(response: Response, group: str = Query(...)):
    try:
        global_config = global_configs.get("global_config_container")
        workflow_service = global_config.factory.create_workflows_service()
        
        if group:
            groupList = group.split(",")

        result = workflow_service.find_all_items(
            groupList, SortKeyPrefixes.WORKFLOW_SK_PREFIX
        )

        if result:
            # fetch workflow details
            for index, workflow_details in enumerate(result):
                tasks_details = []
                # check for tasks property and fetch task details of each task
                for task in workflow_details.get("tasks"):
                    for groupItem in groupList:
                        task_details = await fetch_helper.fetch_item_details(
                            workflow_service,
                            Entities.GROUP,
                            groupItem,
                            Entities.TASK,
                            task.get("id"),
                            global_config.app_config.DEFAULT_GROUP
                        )
                        if task_details:
                            tasks_details.append(task_details)

                workflow_details["tasks"] = tasks_details
                result[index] = workflow_details
            response.status_code = 200
            return {"message": MESSAGES["ALL_WORKFLOWS_FETCHED"], "data": result}
        else:
            response.status_code = 200
            return {"message": MESSAGES["NO_WORKFLOWS_CREATED"], "data": []}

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
