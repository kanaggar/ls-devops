from fastapi import APIRouter, Body, Path
from fastapi.responses import Response
from core.errors import GenericException, InvalidUUIDException
from models.sessions import UpdateSessionsRequestBody
from botocore.exceptions import ClientError
from utils.constant import MESSAGES
from utils.uuid_validation import is_valid_uuid
import logging
from core.events import global_configs

router = APIRouter()


@router.put(
    "/workflows/session/{session_id}",
    name="update-session",
)
async def update_session(
    response: Response,
    session_id: str = Path(...),
    request: UpdateSessionsRequestBody = Body(...),
):
    try:
        if not is_valid_uuid(session_id):
            raise ValueError()
        global_config = global_configs.get("global_config_container")
        session = global_config.factory.create_sessions_service()
        group = request.group
        
        session_updated = session.update_session(
             group, **request.dict(exclude={"group"})
        )
        if session_updated:
            response.status_code = 200
            return {"message": MESSAGES["SESSION_UPDATED"], "data": session_updated}
        else:
            response.status_code = 500
            return {"error": MESSAGES["SESSION_UPDATE_ERROR"]}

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
