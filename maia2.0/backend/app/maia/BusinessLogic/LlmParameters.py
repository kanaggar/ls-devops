import boto3

from openai import AzureOpenAI
from azure.identity import ClientSecretCredential , DefaultAzureCredential

from langchain_aws import ChatBedrock
from langchain_aws import BedrockLLM
from langchain_openai import AzureChatOpenAI

from BusinessLogic.Config import AwsConfig
from BusinessLogic.Constants import LlmInitializationModule, Platform

 
class LlmParametersFactory:
    def __init__(self, model_config , config : AwsConfig) -> None:
        self.model_config = model_config
        self.config = config
 
 
    def create(self, session_state , global_config):
        if not self.model_config:
            return None
 
        platform = self.model_config.get("platform")
        model_name = self.model_config.get("model_name")
        build_config_keys = self.model_config.get('build_config', [])
        build_config_dict = {key: session_state.get(key) for key in build_config_keys} #build config for LLM model kwargs
 
        if platform == Platform.AWS:
            # Use the specified LLM class from model_config to avoid hardcoding enum values for model names.
            if self.model_config.get("class")==LlmInitializationModule.AWS_LLM_CHAT_BEDROCK:
                return AwsLlmChatBedrock(session_state, self.model_config, self.config, build_config_dict)
            elif self.model_config.get("class")==LlmInitializationModule.AWS_IMAGE_GENERATION_LLM:
                return AwsImageGeneration(session_state, self.model_config, self.config)
            return AwsLlmBedrock(session_state, self.model_config, self.config, build_config_dict)
        elif platform == Platform.AZURE:
            if self.model_config.get("class")==LlmInitializationModule.AZURE_LLM:
                return AzureLlms(session_state, self.model_config, self.config, build_config_dict , global_config)
            elif self.model_config.get("class")==LlmInitializationModule.AZURE_IMAGE_GENERATION_LLM:
                return AzureImageGeneration(session_state, self.model_config, self.config, global_config)
            else:
                raise ValueError(f"cannot find the specified class {self.model_config.get('class')}")
 
 
 
class LlmParameters:
    def __init__(self, session_state):
        self.maxLength = session_state.get("maxLength" , 1024)
        self.modelId: str = None
        self.modelName : str = None
        self.temperature = session_state.get("temperature", 1)
        self.topK = session_state.get("top_k", 4)
        self.topP = session_state.get("top_p", 1) or session_state.get("topP", 1)  #Titan model requires the topP attribute in model kwargs
        self.scoreThreshold = session_state.get("scoreThreshold" , 0.5)
    
class AwsLlmChatBedrock(LlmParameters):
    def __init__(self, session_state, model_config, config : AwsConfig , build_config_dict : dict[str]):
        super().__init__(session_state)
        self.modelId = model_config.get("model_id")
        self.modelName = model_config.get("model_name")
        self.config = config
        self.model_config = model_config
        self.bedrock_client = boto3.client(
            service_name=config.BEDROCK_SERVICE,
            endpoint_url=config.BEDROCK_ENDPOINT_URL,
            region_name=config.REGION
        )
        self.build_config_dict = build_config_dict
 
    def llm_initializer(self):
        # Check if the model is deployed in a different region than the configured region.
        if self.model_config.get('region') != self.config.REGION:
            # If the model is in a different region, construct the Bedrock endpoint URL using the specified region.
            bedrock_endpoint_url = f"https://bedrock-runtime.{self.model_config.get('region')}.amazonaws.com"
            self.bedrock_client = boto3.client(
            service_name=self.config.BEDROCK_SERVICE,
            endpoint_url=bedrock_endpoint_url,
            region_name=self.model_config.get("region")
            )
            
        llm = ChatBedrock(
                model_id=self.modelId,
                client=self.bedrock_client,
                streaming= True,
                model_kwargs=self.build_config_dict
            )
        return llm
    
class AwsLlmBedrock(LlmParameters):
    def __init__(self, session_state, model_config, config : AwsConfig , build_config_dict : dict[str]):
        super().__init__(session_state)
        self.modelId = model_config.get("model_id")
        self.modelName = model_config.get("model_name")
        self.config = config
        self.model_config = model_config
        self.bedrock_client = boto3.client(
            service_name=config.BEDROCK_SERVICE,
            endpoint_url=config.BEDROCK_ENDPOINT_URL,
            region_name=config.REGION
        )
        self.build_config_dict = build_config_dict
        self.build_config_dict.pop('top_k', None)
 
    def llm_initializer(self):
        # Check if the model is deployed in a different region than the configured region.
        if self.model_config.get('region') != self.config.REGION:
            # If the model is in a different region, construct the Bedrock endpoint URL using the specified region.
            bedrock_endpoint_url = f"https://bedrock-runtime.{self.model_config.get('region')}.amazonaws.com"
            self.bedrock_client = boto3.client(
            service_name=self.config.BEDROCK_SERVICE,
            endpoint_url=bedrock_endpoint_url,
            region_name=self.model_config.get("region")
            )
        llm = BedrockLLM(
                model_id=self.modelId,
                client=self.bedrock_client,
                streaming= True,
                model_kwargs=self.build_config_dict
            )
        return llm
 
class Gpt(LlmParameters):
    def __init__(self, session_state ,model_config):
        super().__init__(session_state)
        self.frequencyPenalty = session_state.get("frequencyPenalty" , 0)
        self.presencePenalty = session_state.get("presencePenalty" , 0)
        self.CREDENTIAL_ENDPOINT_URL = model_config.get("credential_endpoint_url")
        self.stop = None
    
 
class AzureLlms(Gpt):
    def __init__(self, session_state, model_config , config : AwsConfig , build_config : dict, global_configs):
        super().__init__(session_state , model_config)
        self.modelId = model_config.get("model_id")
        self.modelName = model_config.get("model_name")
        self.config = config
        self.model_config = model_config
        self.open_api_base = f"https://{self.model_config['openai_api_base']}.openai.azure.com/"
        self.build_config = build_config
        self.global_configs = global_configs
        keys_to_remove = {'temperature', 'top_k' , 'maxLength'}
        self.build_config = {k: v for k, v in self.build_config.items() if k not in keys_to_remove}
 
 
    def llm_initializer(self):
        if self.model_config.get("app_hosted_in") == Platform.AZURE:
            # If the app hosted in Azure, use DefaultAzureCredential for authentication.
            default_credential = DefaultAzureCredential()
        elif self.global_configs.azure_credentials.get("azure_tenant_id") and self.global_configs.azure_credentials.get("azure_client_id") and self.global_configs.azure_credentials.get("azure_client_secret"):
             # Otherwise, check if Azure AD credentials are provided.
            default_credential = ClientSecretCredential(self.global_configs.azure_credentials.get("azure_tenant_id"),self.global_configs.azure_credentials.get("azure_client_id"),self.global_configs.azure_credentials.get("azure_client_secret"))
        else:
            raise ValueError("missing credentials for azure open ai")
        token = default_credential.get_token(self.CREDENTIAL_ENDPOINT_URL)
        llm = AzureChatOpenAI(
            azure_endpoint=self.open_api_base,
            openai_api_version=self.model_config.get("openai_api_version"),
            openai_api_type=self.model_config.get("open_api_type"),
            openai_api_key=token.token,
            deployment_name=self.modelId,
            max_tokens=self.maxLength,
            temperature=self.temperature,
            streaming=True,
            top_p=self.build_config.get("top_p"),
            frequency_penalty=self.build_config.get("frequency_penalty"),
            presence_penalty=self.build_config.get("presence_penalty"),
        )
        return llm
    
class AwsImageGeneration(LlmParameters):
    def __init__(self, session_state, model_config , config : AwsConfig):
        super().__init__(session_state)
        self.modelId = model_config.get("model_id")
        self.modelName = model_config.get("model_name")
        self.image_size = session_state.get("image_size")
        self.image_style = session_state.get("image_style")
        self.cfg_scale = session_state.get("cfg_scale")
        self.config = config
        self.bedrock_client = boto3.client(
            service_name=config.BEDROCK_SERVICE,
            endpoint_url=config.BEDROCK_ENDPOINT_URL,
            region_name=config.REGION
        )
        self.model_config = model_config
 
    def llm_initializer(self):
        llm = self.bedrock_client
        return llm


class AzureImageGeneration(LlmParameters):
    def __init__(self, session_state, model_config , config : AwsConfig, global_config):
        super().__init__(session_state)
        self.modelId = model_config.get("model_id")
        self.modelName = model_config.get("model_name")
        self.image_size = session_state.get("image_size")
        self.image_style = session_state.get("image_style")
        self.image_quality = session_state.get("image_quality")
        self.model_config = model_config
        self.config = config
        self.global_configs = global_config
        self.CREDENTIAL_ENDPOINT_URL = model_config.get("credential_endpoint_url")
 
    def llm_initializer(self):
        if self.model_config.get("app_hosted_in") == Platform.AZURE:
            default_credential = DefaultAzureCredential()
        elif self.global_configs.azure_credentials.get("azure_tenant_id") and self.global_configs.azure_credentials.get("azure_client_id") and self.global_configs.azure_credentials.get("azure_client_secret"):
            default_credential = ClientSecretCredential(self.global_configs.azure_credentials.get("azure_tenant_id"),self.global_configs.azure_credentials.get("azure_client_id"),self.global_configs.azure_credentials.get("azure_client_secret"))
        else:
            raise ValueError("missing credentials for azure open ai")
        token = default_credential.get_token(self.CREDENTIAL_ENDPOINT_URL)

        llm = AzureOpenAI(
            api_version=self.model_config.get('openai_api_version'),
            api_key=token.token,
            azure_endpoint=f"https://{self.model_config.get('openai_api_base')}.openai.azure.com/",
            azure_deployment=self.model_config.get('model_id'),
        )
        
        return llm
