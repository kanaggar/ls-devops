from typing import Optional, Union
from BusinessLogic.Config import AwsConfig, AwsDbConfig, AzureConfig, AzureDbConfig
from BusinessLogic.Constants import Platform
from BusinessLogic.Factory.AwsFactory import AwsFactory
from BusinessLogic.Factory.AzureFactory import AzureFactory
from BusinessLogic.Factory.ModelConfigFactory.ModelConfigRepository import ModelConfigRepository
from BusinessLogic.Translation.TranslationService import TranslationService
from DataAccess.Config.AwsConfigRepository import AwsConfigRepository
from DataAccess.Config.AzureConfigRepository import AzureConfigRepository
from DataAccess.AwsRepository import AwsRepository

import os


class Container:

    def __init__(self) -> None:
        self.db_config = None
        self.config_repository = None
        self.app_config: Optional[AwsConfig] = None
        self.factory: Optional[Union[AwsFactory]] = None
        self.secrets_manager = None
        self.repository: Optional[AwsRepository]
        self.model_configs_list = None
        self.azure_credentials = None
        self.translation_service: TranslationService = None

    def create(self) -> None:
        platform = os.environ.get("PLATFORM")
        match platform:
            case Platform.AWS:
                region = os.environ.get("REGION")
                self.db_config = AwsDbConfig(region)
                self.config_repository = AwsConfigRepository(os.environ.get("CONFIG_TABLE"), self.db_config).get_config()
                self.app_config = AwsConfig(self.config_repository, region)
                self.repository = AwsRepository(self.db_config)
                self.factory = AwsFactory(self.app_config, self.db_config)
                
            case Platform.AZURE:
                db_endpoint = os.environ.get("DB_CONNECTION_STRING")
                db_service = os.environ.get("DB_SERVICE")
                self.db_config = AzureDbConfig(db_endpoint, db_service)
                self.config_repository = AzureConfigRepository(os.environ.get("CONFIG_TABLE")).get_config()
                self.app_config = AzureConfig(self.config_repository)
                self.factory = AzureFactory()

        self.secrets_manager = self.factory.create_secrets_manager()
        self.model_configs_list = ModelConfigRepository(self.repository, self.app_config.LLM_CONFIG_TAB).get_model_configs()
        self.azure_credentials = ModelConfigRepository(self.repository, self.app_config.LLM_CONFIG_TAB).get_azure_credentials(self.secrets_manager)
        if self.app_config.TRANSLATION_ENABLED:
            self.translation_service = TranslationService(self.app_config, self.secrets_manager.get_secret("GOOGLE_APPLICATION_CREDENTIALS"))
