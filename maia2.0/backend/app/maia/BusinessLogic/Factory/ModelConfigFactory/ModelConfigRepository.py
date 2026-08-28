
from DataAccess.AwsRepository import AwsRepository
from DataAccess.SecretsManager import SecretsManager


class ModelConfigRepository:
    
    def __init__(self , repository : AwsRepository , table_name) -> None:
        self.table = repository.database.Table(table_name)
        
    def get_model_configs(self):
        items = self.table.scan()['Items']
        model_config_list = [
            {item['key']: {k: v for k, v in item.items() if k != 'key'}}
            for item in items if not item.get('disabled', True)
        ]
        return model_config_list
    
    def get_azure_credentials(self, secrets_manager: SecretsManager):
        model_configs = self.get_model_configs()
        
        for config in model_configs:
            for value in config.values():
                if value.get('platform') == 'azure' and 'azure_credentials' in value:
                    azure_credentials = value['azure_credentials']
                    return {
                        "azure_client_id": secrets_manager.get_secret(azure_credentials.get("azure_client_id")),
                        "azure_tenant_id": secrets_manager.get_secret(azure_credentials.get("azure_tenant_id")),
                        "azure_client_secret": secrets_manager.get_secret(azure_credentials.get("azure_client_secret"))
                    }

        return None

    