from typing import Protocol

from BusinessLogic.LlmParameters import LlmParametersFactory


class Factory(Protocol):
    def create_default_model_name(self) -> str:
        ...

    def create_knowledge_base_service(self, knowledge_base_repository):
        ...

    def create_llm_service(self):
        ...

    def create_knowledge_base_repository(self):
        ...

    def create_log_repository(self):
        ...
            
    def create_secrets_manager(self):
        ...
            
    def create_llm_parameters_factory(self, session_state) -> LlmParametersFactory:
        ...
