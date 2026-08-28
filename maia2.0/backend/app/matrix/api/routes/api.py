from fastapi import APIRouter

from api.routes import health, presigned_url, user_details, delete_resource, retrieve_resource
from api.routes.tool_handler import (
    create_tool, 
    get_all_tools, 
    get_tool, 
    update_tool, 
    delete_tool
)
from api.routes.agent_handler import (
    create_agent, 
    get_agent, 
    get_all_agents, 
    update_agent, 
    delete_agent
)
from api.routes.workflow_execution_handler import (
    execute_work_flow, 
    get_workflow_result
)
from api.routes.workflow_handler import (
    create_workflow, 
    get_all_workflows, 
    get_workflow, 
    update_workflow, 
    delete_workflow
)
from api.routes.task_handler import (
    create_task, 
    delete_task, 
    get_all_tasks, 
    get_task, 
    update_task
)
from api.routes.session_handler import (
    create_session, 
    get_session, 
    get_all_sessions, 
    update_session, 
    delete_session
)



router = APIRouter()

router.include_router(health.router, tags=['health'])
router.include_router(create_tool.router, tags=['create-tool'])
router.include_router(get_tool.router, tags=['get-tool'])
router.include_router(delete_tool.router, tags=['delete-tool'])
router.include_router(get_all_tools.router, tags=['get-all-tools'])
router.include_router(update_tool.router, tags=['update-tool'])
router.include_router(create_agent.router, tags=['create-agent'])
router.include_router(get_all_agents.router, tags=['get-all-agents'])
router.include_router(get_agent.router, tags=['get-agent'])
router.include_router(update_agent.router, tags=['update-agent'])
router.include_router(delete_agent.router, tags=['delete-agent'])
router.include_router(create_workflow.router, tags=['create-workflow'])
router.include_router(update_workflow.router, tags=['update-workflow'])
router.include_router(get_workflow.router, tags=['get-workflow'])
router.include_router(get_all_workflows.router, tags=['get-all-workflows'])
router.include_router(create_task.router, tags=['create-task'])
router.include_router(update_task.router, tags=['update-task'])
router.include_router(get_task.router, tags=['get-task'])
router.include_router(get_all_tasks.router, tags=['get-all-task'])
router.include_router(delete_task.router, tags=['delete-task'])
router.include_router(create_session.router, tags=['create-session'])
router.include_router(get_session.router, tags=['get-session'])
router.include_router(get_all_sessions.router, tags=['get-all-sessions'])
router.include_router(update_session.router, tags=['update-session'])
router.include_router(presigned_url.router, tags=['pre-signed-url'])
router.include_router(execute_work_flow.router, tags=['execute_workflow'])
router.include_router(get_workflow_result.router, tags=['get-workflow-result'])
router.include_router(user_details.router, tags=['get-user-details'])
router.include_router(delete_session.router, tags=['delete-session'])
router.include_router(delete_workflow.router, tags=['delete-workflow'])
router.include_router(delete_resource.router, tags=['delete-resource'])
router.include_router(retrieve_resource.router, tags=['retrieve-resource'])




