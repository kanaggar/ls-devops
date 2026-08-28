from typing import Optional
from BusinessLogic.Factory.Factory import Factory
from BusinessLogic.workflows.AwsWorkflows import AwsWorkflows
from BusinessLogic.Sessions.AwsSessions import AwsSessions
from BusinessLogic.WorkflowExecutor.AwsWorkflowExecutor import AwsWorkflowExecutor
from BusinessLogic.SecretsManager.AwsSecretsManager import AwsSecretsManager
from BusinessLogic.WorkflowExecutor.AwsWorkflowExecutorLog import AwsWorkflowExecutorLog
from config import AwsConfig


class AwsFactory(Factory):
    def __init__(self, config: AwsConfig, workflows_tbl, sessions_tbl, workflows_log_tbl) -> None:
        self._workflows_tbl = workflows_tbl
        self._session_tbl = sessions_tbl
        self._workflows_log_tbl = workflows_log_tbl
        self._config = config

    def create_workflows_service(self) -> AwsWorkflows:
        return AwsWorkflows(self._workflows_tbl, self._config)

    def create_sessions_service(self) -> AwsSessions:
        return AwsSessions(self._session_tbl, self._config)

    def create_executor_service(
        self, metadata: dict = None, session_id: str = None, group: Optional[str] = None, updatedBy: str = None, userId: str = None
    ) -> AwsWorkflowExecutor:
        return AwsWorkflowExecutor(
            self._session_tbl, self._config, metadata, session_id, group, updatedBy, userId
        )
    
    def create_workflows_log_service(self) -> AwsWorkflowExecutorLog:
        return AwsWorkflowExecutorLog(self._workflows_log_tbl)
    
    def create_secrets_manager(self) -> AwsSecretsManager:
        return AwsSecretsManager(self._config)
    
