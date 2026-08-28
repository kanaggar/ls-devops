from fastapi import APIRouter, Query
from fastapi.responses import Response
from core.errors import GenericException
from botocore.exceptions import ClientError
from core.events import global_configs
from utils.constant import MESSAGES, SortKeyPrefixes, Entities
import logging
import utils.fetch_helper as fetch_helper

router = APIRouter()


@router.get(
    "/workflows/tasks",
    name="get-tasks",
)
async def get_all_tasks(response: Response, group : str = Query(...)):
    try:
        global_config = global_configs.get("global_config_container")
        task_service = global_config.factory.create_workflows_service()
        
        if group:
            groupList = group.split(",")

        result = task_service.find_all_items(
            groupList, SortKeyPrefixes.TASK_SK_PREFIX
        )

        if result:
            # fetch task details
            for index, task in enumerate(result):
                # check for tools property and fetch tools details
                if task.get("tools"):
                    tools_details = []
                    for tool in task.get("tools"):
                        tool_details = await fetch_helper.fetch_item_details(
                            task_service,
                            Entities.GROUP,
                            global_config.app_config.DEFAULT_GROUP,
                            Entities.TOOL,
                            tool.get("id"),
                            global_config.app_config.DEFAULT_GROUP,
                        )
                        if tool_details:
                            tools_details.append(tool_details)
                    task["tools"] = tools_details

                # check for agentId property and fetch agent details
                agentId = task.get("agentId")
                if agentId:
                    agent_details = await fetch_helper.fetch_item_details(
                        task_service,
                        Entities.GROUP,
                        task.get("pk"),
                        Entities.AGENT,
                        agentId,
                        global_config.app_config.DEFAULT_GROUP,
                    )
                    print("AGENT DETAILS", agent_details)
                    task["agent"] = agent_details
                result[index] = task
            response.status_code = 200
            return {"message": MESSAGES["ALL_TASKS_FETCHED"], "data": result}
        else:
            response.status_code = 200
            return {"message": MESSAGES["NO_TASKS_CREATED"], "data": []}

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
