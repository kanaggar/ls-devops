from typing import Optional
from fastapi import APIRouter, Path, Response
from core.errors import GenericException, InvalidUUIDException
from botocore.exceptions import ClientError
from utils import fetch_helper
from utils.constant import MESSAGES, Entities
from utils.uuid_validation import is_valid_uuid
import logging
from core.events import global_configs

router = APIRouter()


@router.get(
    "/workflows/session/{session_id}",
    name="get-session",
)
async def get_session(response: Response, session_id: str = Path(...), group: Optional[str] = None):
    try:
        if not is_valid_uuid(session_id):
            raise ValueError()

        global_config = global_configs.get("global_config_container")
        # Using workflows table here instead of session table as we are writing all he info so single table
        session = global_config.factory.create_sessions_service()
        workflow_service = global_config.factory.create_workflows_service()
        if(group == "default" or group == None):
            group = global_config.app_config.DEFAULT_GROUP
        session_details = session.get_session_by_id(
            Entities.GROUP,
            group,
            Entities.SESSION,
            session_id,
        )

        if session_details:
            # fetch workflow details
            workflow_details = await fetch_helper.fetch_item_details(
                workflow_service,
                Entities.GROUP,
                group,
                Entities.WORKFLOW,
                session_details.get("workflowId"),
                global_config.app_config.DEFAULT_GROUP
            )
            if workflow_details:
                session_details["workflow"] = workflow_details

            response.status_code = 200
            return {"message": MESSAGES["SESSION_FETCHED"], "data": session_details}
        else:
            response.status_code = 404
            return {"message": f"{MESSAGES['SESSION_NOT_FOUND']} : {session_id}"}

    except ValueError as e:
        logging.error(f"Invalid UUID error: {e}")
        raise InvalidUUIDException(
            message=MESSAGES["INVALID_UUID"], status_code=422
        ) from e
    except ClientError as e:
        logging.error(f"ClientError in /workflows/sessions: {str(e)}")
        raise GenericException(
            message=MESSAGES["DYNAMODB_CLIENT_ERROR"] + str(e), status_code=500
        ) from e
    except Exception as e:
        logging.error(f"Exception in /workflows/sessions: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e
