import json
import boto3
from botocore.exceptions import ClientError
from loguru import logger

from BusinessLogic.Config import AwsConfig
from DataAccess.SecretsManager.SecretsManager import SecretsManager

class AwsSecretsManager(SecretsManager):
    def __init__(self, config: AwsConfig) -> None:
        self.config = config

    def get_secret(self, secret_id: str) -> str:
        secret_value = self.__get_secret_value()

        # Secrets Manager decrypts the secret value using the associated KMS CMK
        # Depending on whether the secret was a string or binary, only one of these fields will be populated
        if 'SecretString' in secret_value:
            secret_strings = json.loads(secret_value['SecretString'])
            if secret_id in secret_strings.keys():
                return secret_strings[secret_id]
            else:
                return None

    def __get_secret_value(self):
        session = boto3.session.Session()
        client = session.client(
            service_name=self.config.SECRETS_MANAGER_SERVICE,
            region_name=self.config.REGION,
        )
        try:
            get_secret_value_response = client.get_secret_value(
                SecretId=self.config.ARN,
            )
        except ClientError as e:
            logger.error(f'Client Error: {e}')
            self.__handle_error(e, self.config.ARN)
        else:
            return get_secret_value_response
            
    def __handle_error(self, error: ClientError, requested_secret_id: str):
        if error.response['Error']['Code'] == 'ResourceNotFoundException':
            logger.error("The requested secret " + requested_secret_id + " was not found")
        elif error.response['Error']['Code'] == 'InvalidRequestException':
            logger.error("The request was invalid due to:", error)
        elif error.response['Error']['Code'] == 'InvalidParameterException':
            logger.error("The request had invalid params:", error)
        elif error.response['Error']['Code'] == 'DecryptionFailure':
            logger.error("The requested secret can't be decrypted using the provided KMS key:", error)
        elif error.response['Error']['Code'] == 'InternalServiceError':
            logger.error("An error occurred on service side:", error)
        else:
            logger.error("An undefined error occurred:", error)
