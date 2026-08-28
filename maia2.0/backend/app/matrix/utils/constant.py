MESSAGES = {
    "AGENT_CREATED": "Agent created successfully",
    "AGENT_FETCHED": "Agent fetched successfully",
    "AGENT_UPDATED": "Agent updated successfully",
    "AGENT_DELETED": "Agent deleted successfully",
    "AGENT_NOT_FOUND": "Agent not found",
    "ALL_AGENTS_FETCHED": "All agents fetched successfully",
    "NO_AGENTS_CREATED": "There are no agents created",
    "AGENT_UPDATE_ERROR": "Error occurred while updating the agent",
    "AGENT_CREATE_ERROR": "Error occurred while creating the agent",
    "AGENT_DELETE_ERROR": "Error occurred while deleting the agent",
    "SESSION_CREATED": "Session created successfully",
    "SESSION_FETCHED": "Session fetched successfully",
    "SESSION_UPDATED": "Session updated successfully",
    "SESSION_DELETED": "Session deleted successfully",
    "SESSION_NOT_FOUND": "Session not found",
    "ALL_SESSIONS_FETCHED": "All sessions fetched successfully",
    "NO_SESSIONS_CREATED": "There are no sessions created",
    "SESSION_UPDATE_ERROR": "Error occurred while updating the session",
    "SESSION_CREATE_ERROR": "Error occurred while creating the session",
    "SESSION_DELETE_ERROR": "Error occurred while deleting the session",
    "WORKFLOW_CREATED": "Workflow created successfully",
    "WORKFLOW_FETCHED": "Workflow fetched successfully",
    "WORKFLOW_UPDATED": "Workflow updated successfully",
    "WORKFLOW_DELETED": "Workflow deleted successfully",
    "WORKFLOW_NOT_FOUND": "Workflow not found",
    "ALL_WORKFLOWS_FETCHED": "All Workflows fetched successfully",
    "NO_WORKFLOWS_CREATED": "There are no Workflows created",
    "WORKFLOW_UPDATE_ERROR": "Error occurred while updating the workflow",
    "WORKFLOW_CREATE_ERROR": "Error occurred while creating the workflow",
    "WORKFLOW_DELETE_ERROR": "Error occurred while deleting the workflow",
    "TASK_CREATED": "Task created successfully",
    "TASK_FETCHED": "Task fetched successfully",
    "TASK_UPDATED": "Task updated successfully",
    "TASK_DELETED": "Task deleted successfully",
    "TASK_NOT_FOUND": "Task not found",
    "ALL_TASKS_FETCHED": "All Tasks fetched",
    "NO_TASKS_CREATED": "There are no Tasks created",
    "TASK_UPDATE_ERROR": "Error occurred while updating the task",
    "TASK_CREATE_ERROR": "Error occurred while creating the task",
    "TASK_DELETE_ERROR": "Error occurred while deleting the task",
    "TOOL_CREATED": "Tool created successfully",
    "TOOL_FETCHED": "Tool fetched successfully",
    "TOOL_UPDATED": "Tool updated successfully",
    "TOOL_DELETED": "Tool deleted successfully",
    "TOOL_NOT_FOUND": "Tool not found",
    "ALL_TOOLS_FETCHED": "All Tools fetched successfully",
    "NO_TOOLS_CREATED": "There are no Tools created",
    "TOOL_UPDATE_ERROR": "Error occurred while updating the tool",
    "TOOL_CREATE_ERROR": "Error occurred while creating the tool",
    "TOOL_DELETE_ERROR": "Error occurred while deleting the tool",
    "DATABASE_OPERATION_FAILURE": "Error occurred during a database operation",
    "SERVER_ERROR": "An unexpected server error occurred",
    "S3_ERROR": "Error occurred while generating signed url",
    "ACCESS_DENIED_ERROR": "Authentication error",
    "EXPIRED_TOKEN_ERROR": "Access token expired",
    "INVALID_UUID": "Invalid UUID",
    "DYNAMODB_CLIENT_ERROR": "An error occurred while communicating with DynamoDB. Please check the request and try again",
    'ERROR_FETCHING_PUBLIC_KEYS' : 'Error fetching public keys:',
    'BEARER': 'Bearer ',
    'TOKEN_MISSING': 'Token is missing.',
    'INVALID_TOKEN_FORMAT': 'Invalid Token Format',
    'NO_PUBLIC_KEYS': 'Failed to fetch public keys',
    'INVALID_TOKEN': 'Invalid Token',
    'TOKEN_EXPIRED': 'Token has expired',
}


class Platform:
    AWS = "aws"
    AZURE = "azure"


class SessionStatusTypes:
    IN_PROGRESS = "in progress"
    COMPELETED = "completed"
    ERROR = "error"


class SortKeyPrefixes:
    AGENT_SK_PREFIX = "AGENT#"
    TOOL_SK_PREFIX = "TOOL#"
    TASK_SK_PREFIX = "TASK#"
    WORKFLOW_SK_PREFIX = "WORKFLOW#"
    SESSION_SK_PREFIX = "SESSION#"


class Entities:
    AGENT = "AGENT"
    TOOL = "TOOL"
    CONTEXT = "CONTEXT"
    TASK = "TASK"
    WORKFLOW = "WORKFLOW"
    SESSION = "SESSION"
    GROUP = "GROUP"
    
class DBName:
    DYNAMODB = "dynamodb"

class MimeTypes:
    CSV = "text/csv"
    DOC = "application/msword"
    DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    PDF = "application/pdf"
    PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"

class S3WorkflowSessionRootFolder:
    WORKFLOW_SESSIONS_PATH = "workflows_sessions"

class S3WorkflowSessionScope:
    INPUT = "input"
    OUTPUT = "output"