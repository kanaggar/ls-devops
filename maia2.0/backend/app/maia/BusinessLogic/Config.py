
class AwsConfig:
    def __init__(self, config: dict[str], region: str) -> None:
        self.REGION = region
        self.ARN = f"arn:aws:secretsmanager:{region}:{config['secret']}"
        self.BEDROCK_ENDPOINT_URL = f"https://bedrock-runtime.{region}.amazonaws.com"
        self.BEDROCK_SERVICE = "bedrock-runtime"
        self.IN_SESSION_INDEX = config["in_session_index"]
        self.DOCUMENT_BUCKET = config["document_bucket"]
        self.EMBEDDINGS_MODEL = config["embeddings_model"]
        self.EMBEDDINGS_DIMENSION = int(config['embeddings_dimension'])
        self.GRP_TAB = config["grp_tab"]
        self.KB_IDX_TAB = config["kb_idx_tab"]
        self.LOG_TAB = config["log_tab"]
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
        self.GOOGLE_API_KEY = config["google_api_key"]
        self.GOOGLE_CSE_ID = config["google_cse_id"]
        self.GOOGLE_PROJECT_ID = config["google_project_id"]
        self.GOOGLE_PROJECT_LOCATION = config["google_project_location"]
        self.SESSION_TAB = config["sessions_tab"]
        self.AUTHORIZATION_ENDPOINT = config["authorization_endpoint"]
        self.TOKEN_ENDPOINT = config["token_endpoint"]
        self.JWKS_URI = config["jwks_uri"]
        self.REDIRECT_URI = config["redirect_uri"]
        self.SECRET_CLIENT_ID = config["secret_client_id"]
        self.SECRET_CLIENT_SECRET = config["secret_client_secret"]
        self.SCOPE = config["scope"]
        self.MODEL_ID_LLAMA = config["model_id_llama"]
        self.MODEL_NAME_LLAMA = config["model_name_llama"]
        self.MODEL_ID_STABILITY_DIFFUSION = config["model_name_stability_diffusion"]
        self.MODEL_NAME_STABILITY_DIFFUSION = config["model_id_stability_diffusion"]
        self.WORKFLOWS_ENABLED = config["workflows_enabled"]
        self.APP_PRIMARY_TITLE = config["app_primary_title"]
        self.APP_SECONDARY_TITLE = config["app_secondary_title"]
        self.IMAGE_GENERATION_ENABLED = config["image_generation_enabled"]        
        self.LLM_CONFIG_TAB = config['llms_config_tab']
        self.USER_GROUP_ADVANCED = config['grp_adv']
        self.VERBOSE_MODE = config['verbose_mode']
        self.KB_INTERNET_SEARCH_ENABLED = config["kb_internet_search_enabled"]  
        self.DEFAULT_GROUP = config["default_grp"]
        self.API_GATEWAY_STREAMING_ENABLED = config["api_gateway_streaming_enabled"]
        self.TRANSLATION_ENABLED = config['translation_enabled']
        self.ISSUER = config['issuer']
        self.AUDIENCE = config['audience']
        self.SYSTEM_PROMPTS = config["system_prompts"]
        self.CHAT_DEFAULT_GROUP = config["chat_default_group"]
        self.INTERNET_SEARCH_ENABLED = config["internet_search_enabled"]



class AwsDbConfig:
    def __init__(self, region: str) -> None:
        self.REGION: str = region
        self.DB_ENDPOINT_URL: str = f"https://dynamodb.{region}.amazonaws.com"
        self.DB_SERVICE: str = "dynamodb"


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


class AzureDbConfig:
    def __init__(self, db_endpoint: str, db_service: str) -> None:
        self.DB_ENDPOINT_URL = f"https://{db_endpoint}.documents.azure.com/"
        self.DB_SERVICE = db_service
