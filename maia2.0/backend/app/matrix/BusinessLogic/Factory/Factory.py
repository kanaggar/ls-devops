from typing import Protocol

class Factory(Protocol):

    def create_workflows_service():
        ...

    def create_executor_service():
        ...

    def create_secrets_manager(self):
        ...