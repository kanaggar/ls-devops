from fastapi import APIRouter, Body, Response
from core.errors import GenericException
from models.sessions import AddSessionsRequestBody
from botocore.exceptions import ClientError
from core.events import global_configs

from utils.constant import MESSAGES
import logging


router = APIRouter()


@router.post(
    "/workflows/session",
    name="create-session",
)
async def create_session(
    response: Response, request: AddSessionsRequestBody = Body(...)
):
    try:
        global_config = global_configs.get("global_config_container")
        session = global_config.factory.create_sessions_service()
        group = request.group
        
        session_id = session.create_session(
            group, **request.dict(exclude={"group"})
        )

        if session_id:
            response.status_code = 201
            return {"message": MESSAGES["SESSION_CREATED"], "data": session_id}
        else:
            response.status_code = 500
            return {"error": MESSAGES["SESSION_CREATE_ERROR"]}

    except ClientError as e:
        logging.error(f"ClientError in  /workflows/sessions: {str(e)}")
        raise GenericException(
            message=MESSAGES["DYNAMODB_CLIENT_ERROR"] + str(e), status_code=500
        ) from e

    except Exception as e:
        logging.error(f"Exception in /workflows/sessions: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e
