from typing import Optional
from fastapi import APIRouter, Path, Query
from fastapi.responses import Response
import logging
from core.errors import GenericException
from core.events import global_configs

from utils.constant import MESSAGES, S3WorkflowSessionRootFolder, S3WorkflowSessionScope
from utils.get_data_from_s3 import read_json_from_s3
from utils.generate_presigned_url_for_resource import generate_presigned_url_for_resource

router = APIRouter()

@router.get(
    "/workflows/workflow/execution/result/{session_id:path}",
    name="get_workflow_execution_result",
)
async def get_workflow_result(
    response: Response,
    session_id: str = Path(..., title="The path to the JSON file on S3"),
    userId: str = Query(..., description="User ID"),
    group: Optional[str]=None
):
    try:
        base_path = f"{S3WorkflowSessionRootFolder.WORKFLOW_SESSIONS_PATH}/{group}/{userId}/{session_id}/{S3WorkflowSessionScope.OUTPUT}"
        file_path = f"{base_path}/result.json"
        global_config = global_configs.get("global_config_container")
        session_service = global_config.factory.create_sessions_service()
        session_details = session_service.get_session_by_id(
            "GROUP", group, "SESSION", session_id
        )

        if session_details:
            if session_details.get("status") == "error":
                return {
                    "isResultPresent": False,
                    "message": "Error occured during the previous execution of the session , please try again",
                    "status": session_details.get("status"),
                }
            if session_details.get("status") == "":
                return {
                    "isResultPresent": False,
                    "message": "Session loaded successfully",
                }
            if session_details.get("status") == "completed":
                result_data = read_json_from_s3(file_path)
  
                if f"{base_path}/generated-image-" in result_data.get("final_output"):
                    result_data["final_output"] = generate_presigned_url_for_resource(result_data.get("final_output"), global_config.app_config.REGION, global_config.app_config.DOCUMENT_BUCKET)

                if result_data:
                    response.status_code = 200
                    return {
                        "author": session_details.get("createdBy"),
                        "isResultPresent": True,
                        "data": result_data,
                        "sessionId": session_id,
                        "status": session_details.get("status"),
                    }
                else:
                    response.status_code = 404
                    return {
                        "isResultPresent": False,
                        "message": "Session history not found",
                        "status": session_details.get("status"),
                    }
            else:
                response.status_code = 200
                return {
                    "message": "Session still in progress in the background",
                    "status": session_details.get("status"),
                }
        else:
            response.status_code = 404
            return {"message": f"session was not found , session id:{session_id}"}
    except Exception as e:
        logging.error(f"Error from get workflow result: {e}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e
