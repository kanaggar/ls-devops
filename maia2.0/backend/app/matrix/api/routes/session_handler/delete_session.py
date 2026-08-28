from fastapi import APIRouter, Path, Query, Response
from core.errors import GenericException, InvalidUUIDException
from botocore.exceptions import ClientError
from utils.constant import MESSAGES, S3WorkflowSessionRootFolder
from utils.uuid_validation import is_valid_uuid
import logging
from core.events import global_configs
import boto3

router = APIRouter()


@router.delete(
    "/workflows/session/{session_id}",
    name="delete-session",
)
async def delete_session(response: Response, session_id: str = Path(...), group: str = None, userId: str = Query(..., description="UserId")):
    try:
        if not is_valid_uuid(session_id):
            raise ValueError()
        global_config = global_configs.get("global_config_container")
        # Using workflows table here instead of session table as we are writing all the info to single table
        session = global_config.factory.create_sessions_service()

       
       # delete the file from s3 both input and output
        s3_client = boto3.client(
            "s3", region_name=global_config.app_config.REGION
        )
        folder_path = f"{S3WorkflowSessionRootFolder.WORKFLOW_SESSIONS_PATH}/{group}/{userId}/{session_id}/"

        s3_response = s3_client.list_objects_v2(Bucket=global_config.app_config.DOCUMENT_BUCKET, Prefix=folder_path)

        if 'Contents' in s3_response:
            for obj in s3_response['Contents']:
                s3_client.delete_object(Bucket=global_config.app_config.DOCUMENT_BUCKET, Key=obj['Key'])

        result = session.delete_session(
            group, session_id
        )

        if result is not None:
            response.status_code = 200
            return {"message": MESSAGES["SESSION_DELETED"], "data": result}
        else:
            response.status_code = 500
            return {"error": MESSAGES["SESSION_DELETE_ERROR"]}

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
        logging.error(f"Exception in /workflows/sessions : {str(e)}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e
