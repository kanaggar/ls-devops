from typing import Optional
from fastapi import APIRouter, Response, Query
from core.errors import GenericException
from utils.constant import MESSAGES, SortKeyPrefixes, Entities
from utils import fetch_helper
import logging
from core.events import global_configs
from botocore.exceptions import ClientError

router = APIRouter()


@router.get(
    "/workflows/sessions",
    name="get-all-sessions",
)
async def get_all_sessions(response: Response, group: Optional[str] = Query(...)):
    try:
        global_config = global_configs.get("global_config_container")
        session = global_config.factory.create_sessions_service()
        workflow_service = global_config.factory.create_workflows_service()
        
        if group:
            groupList = group.split(",")
    
        result = session.find_all_sessions(
            groupList, SortKeyPrefixes.SESSION_SK_PREFIX
        )

        if result:
            # fetch workflow details
            for index, session_details in enumerate(result):
                for groupItem in groupList:
                    workflow_details = await fetch_helper.fetch_item_details(
                        workflow_service,
                        Entities.GROUP,
                        groupItem,
                        Entities.WORKFLOW,
                        session_details.get("workflowId"),
                        global_config.app_config.DEFAULT_GROUP
                    )
                    if workflow_details:
                        session_details["workflow"] = workflow_details
                result[index] = session_details
            response.status_code = 200
            return {"message": MESSAGES["ALL_SESSIONS_FETCHED"], "data": result}
        else:
            response.status_code = 200
            return {"message": MESSAGES["NO_SESSIONS_CREATED"], "data": []}

    except ClientError as e:
        logging.error(f"ClientError in /workflows/sessions: {str(e)}")
        raise GenericException(
            message=MESSAGES["DYNAMODB_CLIENT_ERROR"] + str(e), status_code=500
        ) from e

    except Exception as e:
        logging.error(f"Exception in /workflows/sessions : {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e
