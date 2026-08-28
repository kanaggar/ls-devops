from typing import Optional, Union
from BusinessLogic.Factory.AwsFactory import AwsFactory
from BusinessLogic.Factory.ModelConfigFactory.ModelConfigRepository import (
    ModelConfigRepository,
)
from utils.constant import Platform
from config import AwsConfig, AwsDynamoDbConfig, AwsConfigRepository, AwsRepository
import os


class Container:

    def __init__(self) -> None:
        self.session_tbl = None
        self.workflows_tbl = None
        self.factory: Optional[Union[AwsFactory]] = None
        self.repository: Optional[AwsRepository] = None
        self.app_config: Optional[AwsConfig] = None
        self.model_configs_list = None
        self.secrets_manager = None
        self.azure_credentials = None

    def create(self) -> None:
        platform = os.environ.get("PLATFORM")
        match platform:
            case Platform.AWS:
                region = os.environ.get("REGION")
                db_config = AwsDynamoDbConfig(region)
                self.config = AwsConfigRepository(
                    os.environ.get("CONFIG_TABLE"), db_config
                ).get_config()

                self.app_config = AwsConfig(self.config, region)
                self.repository = AwsRepository(db_config)
                self.workflows_tbl = AwsConfigRepository(
                    self.app_config.WORKFLOWS_TBL, db_config
                )
                self.session_tbl = AwsConfigRepository(
                    self.app_config.SESSIONS_TBL, db_config
                )
                self.workflows_log_tbl = AwsConfigRepository(
                    self.app_config.WORKFLOW_LOG_TAB, db_config
                )
                self.factory = AwsFactory(
                    self.app_config, self.workflows_tbl, self.session_tbl, self.workflows_log_tbl
                )
        self.model_configs_list = ModelConfigRepository(
            self.repository, self.app_config.LLM_CONFIG_TAB
        ).get_model_configs()
        self.secrets_manager = self.factory.create_secrets_manager()
        self.azure_credentials = ModelConfigRepository(
            self.repository, self.app_config.LLM_CONFIG_TAB
        ).get_azure_credentials(self.secrets_manager)
