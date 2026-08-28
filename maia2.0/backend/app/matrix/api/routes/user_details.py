from fastapi import APIRouter, Body
from fastapi.responses import Response
from core.errors import GenericException
from utils.validate_token import decode_token, fetch_user_details
from models.auth_details import AuthDetailsRequestBody

from utils.constant import MESSAGES
from utils.constant import MESSAGES
import logging
from core.events import get_global_config
from core.events import global_configs
router = APIRouter()


@router.post(
    "/workflows/userdetails",
    name="userdetails",
)
async def user_details(response: Response, request: AuthDetailsRequestBody = Body(...)):
    try:
        is_valid_user = False
        is_admin_user = False

        global_config = global_configs.get("global_config_container")

        client_id = global_config.secrets_manager.get_secret(
            global_config.app_config.SECRET_CLIENT_ID
        )
        client_secret = global_config.secrets_manager.get_secret(
            global_config.app_config.SECRET_CLIENT_SECRET
        )
        decoded_token = decode_token(
            client_id,
            client_secret,
            request.code,
            request.state,
            global_config.app_config.REDIRECT_URI,
            global_config.app_config.SCOPE,
            global_config.app_config.TOKEN_ENDPOINT,
        )
        user_details = fetch_user_details(decoded_token)

        is_valid_user = bool(user_details["groups"])
        is_admin_user = bool(user_details["adminGrp"])

        if is_valid_user:
            if is_admin_user:
                response.status_code = 200
                is_admin_user_dict = {"admin": True, "validUser": True}
                is_admin_user_dict.update(user_details)
                return is_admin_user_dict
            else:
                response.status_code = 200
                is_valid_dict = {"admin": False, "validUser": True}
                is_valid_dict.update(user_details)
                return is_valid_dict
        else:
            response.status_code = 403
            invalid_user = {"admin": False, "validUser": False}
            invalid_user.update(user_details)
            return invalid_user

    except Exception as e:
        logging.error(f"Exception in /userdetails: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e
