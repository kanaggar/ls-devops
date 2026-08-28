from fastapi import APIRouter, Body , Request
from fastapi.responses import Response
from core.errors import GenericException
from utils.validate_token import decode_token, fetch_user_details
from models.auth_details import AuthDetailsRequestBody
from utils.constant import MESSAGES, ROUTER_DESCRIPTION
from loguru import logger
from core.events import global_configs

router = APIRouter()


@router.post(
    "/maia/user",
    name="userdetails",
    description=ROUTER_DESCRIPTION["USER_DETAILS_DESC"]
)
async def user_details(response: Response, request_headers : Request, request: AuthDetailsRequestBody = Body(...)):
    try:
        access_token = request_headers.headers.get("Authorization")
        if not access_token:
            response.status_code = 403
            raise ValueError("access token is not present in the Authorization header")
        
        if access_token.startswith("Bearer "):
            access_token = access_token.split(" ")[1]
            
        decoded_token = decode_token(
            request.idToken , access_token
        )
        logger.info("Fetching user details")
        user_details = fetch_user_details(decoded_token)

        # Below validations are performed to add log comments only
        is_valid_user = bool(user_details["departments"] or user_details["isAdvancedUser"])
        is_admin_user = False
        for dept in user_details["departments"]:
            if dept["isAdmin"]:
                is_admin_user = True
                break

        if is_valid_user:
            logger.info("Recognized as valid user")
            if is_admin_user:
                logger.info("Recognized as admin")
            response.status_code = 200
            return user_details
        else:
            logger.info("Recognized as invalid user")
            response.status_code = 403
            invalid_user = {"admin": False, "validUser": False}
            invalid_user.update(user_details)
            return invalid_user
        
    except Exception as e:
        logger.error(f"Exception in /userdetails: {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e
