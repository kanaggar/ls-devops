from BusinessLogic.Config import AwsConfig , AwsDbConfig
from BusinessLogic.Factory.Factory import Factory
from BusinessLogic.KnowledgeBase.AwsKnowledgeBaseService import AwsKnowledgeBaseService
from DataAccess.KnowledgeBase.AwsKnowledgeBaseRepository import AwsKnowledgeBaseRepository
from DataAccess.Log.AwsLogRepository import AwsLogRepository
from DataAccess.FileUploads.AwsFileUploadsRepository import AwsFileUploadsRepository
from DataAccess.SecretsManager.AwsSecretsManager import AwsSecretsManager
from BusinessLogic.LlmService.AwsLlmService import AwsLlmService

class AwsFactory(Factory):
    def __init__(self, config: AwsConfig , db_config : AwsDbConfig) -> None:
        self._config = config
        self._db_config = db_config

    def create_default_model_name(self) -> str:
        return self._config.MODEL_NAME_CLAUDE

    def create_knowledge_base_service(self, knowledge_base_repository: AwsKnowledgeBaseRepository) -> AwsKnowledgeBaseService:
        return AwsKnowledgeBaseService(knowledge_base_repository , self._config)

    def create_llm_service(self , secrets_manager) -> AwsLlmService:
        return AwsLlmService(self._config , secrets_manager)
    
    def create_knowledge_base_repository(self) -> AwsKnowledgeBaseRepository:
        return AwsKnowledgeBaseRepository(self._config , self._db_config)

    def create_log_repository(self) -> AwsLogRepository:
        return AwsLogRepository(self._config , self._db_config)

    def create_secrets_manager(self) -> AwsSecretsManager:
        return AwsSecretsManager(self._config)
    
    def create_file_uploads_repository(self) -> AwsFileUploadsRepository:
        return AwsFileUploadsRepository(self._config , self._db_config)
