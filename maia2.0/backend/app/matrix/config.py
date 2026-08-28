from functools import lru_cache
import os
import boto3
from botocore.exceptions import ClientError
from typing import Protocol
import json
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient


class AwsDynamoDbConfig:
    def __init__(self, region: str) -> None:
        self.REGION: str = region
        self.DB_ENDPOINT_URL: str = f"https://dynamodb.{region}.amazonaws.com"
        self.DB_SERVICE: str = "dynamodb"


class AwsRepository:
    def __init__(self, config: AwsDynamoDbConfig) -> None:
        self.database = boto3.resource(
            service_name=config.DB_SERVICE,
            endpoint_url=config.DB_ENDPOINT_URL,
            region_name=config.REGION,
        )


class AwsConfigRepository(AwsRepository):
    def __init__(self, table_name: str, config) -> None:
        super().__init__(config)
        self.table = self.database.Table(table_name)

    def get_config(self) -> dict[str]:
        items = self.table.scan()["Items"]
        return {item["key"]: item["val"] for item in items}


class AwsConfig:
    def __init__(self, config: dict[str], region: str) -> None:
        self.REGION = region
        self.ARN = f"arn:aws:secretsmanager:{region}:{config['secret']}"
        self.BEDROCK_ENDPOINT_URL = f"https://bedrock-runtime.{region}.amazonaws.com"
        self.BEDROCK_SERVICE = "bedrock-runtime"
        self.REDIRECT_URI = config["redirect_uri"]
        self.SCOPE = config["scope"]
        self.DOCUMENT_BUCKET = config["document_bucket"]
        self.EMBEDDINGS_MODEL = config["embeddings_model"]
        self.GRP_TAB = config["grp_tab"]
        self.KB_IDX_TAB = config["kb_idx_tab"]
        self.LOG_TAB = config["log_tab"]
        self.WORKFLOW_LOG_TAB = config["workflow_log"]
        self.MODEL_ID_CLAUDE = config["model_id_claude"]
        self.MODEL_ID_JURASSIC = config["model_id_jurassic"]
        self.MODEL_ID_TITAN = config["model_id_titan"]
        self.MODEL_NAME_CLAUDE = config["model_name_claude"]
        self.MODEL_NAME_JURASSIC = config["model_name_jurassic"]
        self.MODEL_NAME_TITAN = config["model_name_titan"]
        self.S3_SERVICE = "s3"
        self.SEARCH_ENDPOINT_URL = (
            f"{config['search_endpoint_url']}.{region}.aoss.amazonaws.com"
        )
        self.SEARCH_SERVICE = "aoss"
        self.SECRETS_MANAGER_SERVICE = "secretsmanager"
        self.GOOGLE_API_KEY = aws_get_secret(
            config["google_api_key"],
            self.SECRETS_MANAGER_SERVICE,
            self.REGION,
            self.ARN,
        )
        self.GOOGLE_CSE_ID = aws_get_secret(
            config["google_cse_id"], self.SECRETS_MANAGER_SERVICE, self.REGION, self.ARN
        )
        self.AUTHORIZATION_ENDPOINT = config["authorization_endpoint"]
        self.SESSION_TAB = config["sessions_tab"]
        self.TOKEN_ENDPOINT = config["token_endpoint"]
        self.bedrock_client = boto3.client(
            service_name=self.BEDROCK_SERVICE,
            endpoint_url=f"https://bedrock-runtime.{self.REGION}.amazonaws.com",
            region_name=f"{self.REGION}",
        )
        self.DEFAULT_GROUP = config["default_grp"]
        self.WORKFLOWS_TBL = config["workflows_tab"]
        self.SESSIONS_TBL =  config["workflows_session_tab"]
        self.LLM_CONFIG_TAB = config["llms_config_tab"]
        self.USER_GROUP_ADVANCED = config["grp_adv"]
        self.VERBOSE_MODE = config['verbose_mode']

        self.SECRET_CLIENT_ID = config["secret_client_id"]
        self.SECRET_CLIENT_SECRET = config["secret_client_secret"]
        self.ISSUER = config['issuer']
        self.AUDIENCE = config['audience']
        self.JWKS_URI = config["jwks_uri"]

        # There is no stop sequence in bedrock meta model: https://github.com/langchain-ai/langchain/issues/20053


class AzureConfig:
    def __init__(self, config: dict[str]) -> None:
        self.BLOB_STORAGE_ENDPOINT_URL = (
            f"https://{config['blob_storage_endpoint_url']}.blob.core.windows.net"
        )
        self.CREDENTIAL_ENDPOINT_URL = "https://cognitiveservices.azure.com/.default"
        self.DOCUMENT_CONTAINER = config["document_container"]
        self.EMBEDDINGS_DEPLOYMENT = config["embeddings_deployment"]
        self.EMBEDDINGS_MODEL = config["embeddings_model"]
        self.GRP_TAB = config["grp_tab"]
        self.KB_IDX_TAB = config["kb_idx_tab"]
        self.LOG_TAB = config["log_tab"]
        self.WORKFLOW_LOG_TAB = config["workflow_log"]
        self.MODEL_ID_GPT35 = config["model_id_gpt35"]
        self.MODEL_ID_GPT4 = config["model_id_gpt4"]
        self.MODEL_NAME_GPT35 = config["model_name_gpt35"]
        self.MODEL_NAME_GPT4 = config["model_name_gpt4"]
        self.KEY_VAULT_ENDPOINT_URL = (
            f"https://{config['key_vault_endpoint_url']}.vault.azure.net"
        )
        self.OPENAI_API_BASE = f"https://{config['openai_api_base']}.openai.azure.com/"
        self.OPENAI_API_TYPE = "azure_ad"
        self.OPENAI_API_VERSION = config["openai_api_version"]
        self.SEARCH_ENDPOINT_URL = (
            f"https://{config['search_endpoint_url']}.search.windows.net/"
        )
        self.SECRET_COGNITIVE_SEARCH = config["secret_cognitive_search"]
        self.SECRET_STORAGE_ACCOUNT = config["secret_storage_account"]
        self.GOOGLE_API_KEY = config["google-api-key"]
        self.GOOGLE_CSE_ID = config["google-cse-id"]
        self.AZURE_OPENAI_API_KEY = (
            azure_get_secret(
                config["azure_openai_api_key"],
                self.SECRETS_MANAGER_SERVICE,
                self.REGION,
                self.ARN,
            )
            if "azure_openai_api_key" in config
            else None
        )  # self.secret.get_secret('azure_openai_api_key') if 'azure_openai_api_key' in config  else 'None'
        self.AZURE_OPENAI_API_VERSION = (
            config["azure_openai_api_version"]
            if "azure_openai_api_version" in config
            else None
        )
        self.AZURE_OPENAI_MODEL_DEPLOYMENT_NAME = (
            config["azure_openai_model_deployment_name"]
            if "azure_openai_model_deployment_name" in config
            else None
        )
        self.AZURE_OPENAI_ENDPOINT = (
            config["azure_openai_endpoint"]
            if "azure_openai_endpoint" in config
            else None
        )
        self.AZURE_FORM_RECOGNIZER_ENDPOINT = (
            config["azure_form_recognizer_endpoint"]
            if "azure_form_recognizer_endpoint" in config
            else None
        )
        self.AZURE_FORM_RECOGNIZER_KEY = (
            azure_get_secret(
                config["azure_form_recognizer_key"],
                self.SECRETS_MANAGER_SERVICE,
                self.REGION,
                self.ARN,
            )
            if "azure_form_recognizer_key" in config
            else None
        )


@lru_cache(maxsize=128)
def __get_secret_value(secrets_manager_service, region, arn):
    session = boto3.session.Session()
    client = session.client(
        service_name=secrets_manager_service,
        region_name=region,
    )
    try:
        get_secret_value_response = client.get_secret_value(
            SecretId=arn,
        )
    except ClientError as e:
        __handle_error(e, arn)
        return None
    else:
        return get_secret_value_response


def aws_get_secret(secret_id: str, secrets_manager_service, region, arn) -> str:
    secret_value = __get_secret_value(secrets_manager_service, region, arn)
    if secret_value is None:
        return None

    if "SecretString" in secret_value:
        secret_strings = json.loads(secret_value["SecretString"])
        if secret_id in secret_strings:
            return secret_strings[secret_id]
    return None


def __handle_error(error: ClientError, requested_secret_id: str):
    if error.response["Error"]["Code"] == "ResourceNotFoundException":
        print("The requested secret " + requested_secret_id + " was not found")
    elif error.response["Error"]["Code"] == "InvalidRequestException":
        print("The request was invalid due to:", error)
    elif error.response["Error"]["Code"] == "InvalidParameterException":
        print("The request had invalid params:", error)
    elif error.response["Error"]["Code"] == "DecryptionFailure":
        print(
            "The requested secret can't be decrypted using the provided KMS key:", error
        )
    elif error.response["Error"]["Code"] == "InternalServiceError":
        print("An error occurred on service side:", error)
    else:
        print("An undefinded error occured:", error)


def azure_get_secret(self, key_vault_endpoint_url, secret_id) -> None:
    credential = DefaultAzureCredential()
    self.client = SecretClient(vault_url=key_vault_endpoint_url, credential=credential)
    return self.client.get_secret(secret_id).value
