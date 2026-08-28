import uuid
from azure.cosmos import CosmosClient
from azure.identity import DefaultAzureCredential
from kink import inject

from BusinessLogic.Config import AzureDbConfig


@inject
class AzureRepository:
    def __init__(self, config: AzureDbConfig) -> None:
        default_credential = DefaultAzureCredential()
        client = CosmosClient(config.DB_ENDPOINT_URL, default_credential)
        self.database = client.get_database_client(config.DB_SERVICE)

    def get_random_uuid(self) -> str:
        return str(uuid.uuid4())
