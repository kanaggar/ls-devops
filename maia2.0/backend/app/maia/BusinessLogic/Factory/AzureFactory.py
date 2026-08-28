from kink import inject

from BusinessLogic.Config import AzureConfig
from BusinessLogic.Factory.Factory import Factory
from BusinessLogic.KnowledgeBase.AzureKnowledgeBaseService import (
    AzureKnowledgeBaseService,
)
from DataAccess.KnowledgeBase.AzureKnowledgeBaseRepository import (
    AzureKnowledgeBaseRepository,
)
from DataAccess.FileUploads.AzureFileUploadsRepository import AzureFileUploadsRepository
from DataAccess.Log.AzureLogRepository import AzureLogRepository
from DataAccess.SecretsManager.AzureSecretsManager import AzureSecretsManager


class AzureFactory(Factory):
    def __init__(self, config: AzureConfig) -> None:
        self._config = config

    def create_default_model_name(self) -> str:
        return self._config.MODEL_NAME_GPT35

    def create_knowledge_base_service(
        self, knowledge_base_repository: AzureKnowledgeBaseRepository
    ) -> AzureKnowledgeBaseService:
        return AzureKnowledgeBaseService(knowledge_base_repository)

    def create_knowledge_base_repository(self) -> AzureKnowledgeBaseRepository:
        return AzureKnowledgeBaseRepository()

    def create_secrets_manager(self) -> AzureSecretsManager:
        return AzureSecretsManager()

    def create_file_uploads_repository(self) -> AzureFileUploadsRepository:
        return AzureFileUploadsRepository(self._config)
