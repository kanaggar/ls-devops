from azure.keyvault.secrets import SecretClient
from azure.identity import DefaultAzureCredential

from BusinessLogic.SecretsManager.SecretsManager import SecretsManager



class AzureSecretsManager(SecretsManager):
    ...
    # def __init__(self, config: AzureConfig) -> None:
    #     credential = DefaultAzureCredential()
    #     self.client = SecretClient(
    #         vault_url=config.KEY_VAULT_ENDPOINT_URL,
    #         credential=credential
    #     )

    # def get_secret(self, secret_id: str) -> str:
    #     return self.client.get_secret(secret_id).value
