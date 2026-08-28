from fastapi import APIRouter, Response , BackgroundTasks
import logging

from  core.errors import GenericException
from   models.workflow_execution import ExecuteWorkFlowRequestBody
from   utils.constant import MESSAGES
from  core.events import global_configs

    
router = APIRouter()

@router.post(
        '/workflows/workflow/execute',
        name='execute_workflow'
        )
async def execute_workflow(response : Response,metadata_info: ExecuteWorkFlowRequestBody , background_task : BackgroundTasks):
    metadata = metadata_info.metadata
    sessionId = metadata_info.sessionId
    group= metadata_info.group
    userId = metadata_info.userId
    updatedBy = metadata_info.updatedBy


    try:
        global_config = global_configs.get("global_config_container")
        validator = global_config.factory.create_executor_service(metadata , sessionId, group, updatedBy, userId)
        background_task.add_task(validator.start_execution , global_config)
        response.status_code = 200
        return {"sessionId": sessionId, "result": "queued"}
    except Exception as e:
        logging.error(f"Error occured in execute workflow: {e}")
        raise GenericException(
            message=MESSAGES["SERVER_ERROR"] + str(e), status_code=500
        ) from e
