from BusinessLogic.SecretsManager.AzureSecretsManager import AzureSecretsManager
from config import AzureConfig
from BusinessLogic.Factory.Factory import Factory
from workflows.AzureWorkflows import AzureWorkflows
from BusinessLogic.WorkflowExecutor.AzureWorkflowExecutor import AzureWorkflowExecutor


class AzureFactory(Factory):
    def __init__(self, workflows_tbl , sessions_tbl) -> None:
        self._workflows_tbl = workflows_tbl
        self._session_tbl = sessions_tbl

    def create_workflows_service(self)->AzureWorkflows:
        return AzureWorkflows(self._workflows_tbl)
    
    def create_executor_service(self)->AzureWorkflowExecutor:
        return AzureWorkflowExecutor
    
    def create_secrets_manager(self) -> AzureSecretsManager:
        return AzureSecretsManager()