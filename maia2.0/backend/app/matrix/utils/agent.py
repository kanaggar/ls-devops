from crewai import Agent
from langchain_aws import ChatBedrock, Bedrock
from models.agent import LlmInitializationModule
from langchain_openai import AzureChatOpenAI
from config import AwsConfig
from azure.identity import ClientSecretCredential , DefaultAzureCredential
from utils.filter_model_config import filter_model_config
from utils.constant import Platform
import boto3
from utils.constant import Platform


 
claude_model_kwargs = {
    # "max_tokens": 2048,
    "temperature": 1,
    "top_k": 4,
    "top_p": 0.999
    # "stop_sequences": ["\n\nHuman\n\nAI"],
    # "anthropic_version": "bedrock-2023-05-31"
 
}
 
class Agents():
 
    def __init__(self, metadata: dict , config : AwsConfig, global_configs):
        self.global_config= config
        self.metadata = metadata
        self.model_configs = global_configs.model_configs_list
        self.global_configs = global_configs
        self.filtered_model_config = None
        self.llm = None
    
    def model_initializer(self, agent_data):
        if agent_data.get("llm"):
            self.filtered_model_config = filter_model_config(self.model_configs, agent_data["llm"])

        platform = self.filtered_model_config.get("platform")
        model_class = self.filtered_model_config.get("class")

        if platform == Platform.AWS:
            bedrock_endpoint_url = f"https://bedrock-runtime.{self.filtered_model_config.get('region')}.amazonaws.com"
            bedrock_client = boto3.client(
            service_name=self.global_config.BEDROCK_SERVICE,
            endpoint_url=bedrock_endpoint_url,
            region_name=self.filtered_model_config.get("region")
            )
            if model_class == LlmInitializationModule.AWS_LLM_CHAT_BEDROCK:
                self.llm = ChatBedrock(
                    model_id=self.filtered_model_config.get("model_id"),
                    client=bedrock_client,
                    model_kwargs=claude_model_kwargs
                )
            elif model_class == LlmInitializationModule.AWS_LLM_BEDROCK:
                self.llm = Bedrock(
                    model_id=self.filtered_model_config.get("model_id"),
                    client=bedrock_client,
                    model_kwargs=claude_model_kwargs
                )
            else:
                raise ValueError(f"Cannot find the specified class: {model_class}")

        elif platform == Platform.AZURE:
            if model_class != LlmInitializationModule.AZURE_LLM:
                raise ValueError(f"Cannot find the specified class: {model_class}")

            open_api_base = f"https://{self.filtered_model_config['openai_api_base']}.openai.azure.com/"
            app_hosted_in_azure = self.filtered_model_config.get("app_hosted_in") == Platform.AZURE

            azure_credentials = self.global_configs.azure_credentials
            if app_hosted_in_azure:
                default_credential = DefaultAzureCredential()
            elif (azure_credentials.get("azure_tenant_id") and 
                azure_credentials.get("azure_client_id") and 
                azure_credentials.get("azure_client_secret")):
                default_credential = ClientSecretCredential(
                    azure_credentials["azure_tenant_id"],
                    azure_credentials["azure_client_id"],
                    azure_credentials["azure_client_secret"]
                )
            else:
                raise ValueError("Missing credentials for Azure OpenAI")

            token = default_credential.get_token(self.filtered_model_config.get("credential_endpoint_url"))

            self.llm = AzureChatOpenAI(
                azure_endpoint=open_api_base,
                openai_api_version=self.filtered_model_config.get("openai_api_version"),
                openai_api_type=self.filtered_model_config.get("open_api_type"),
                openai_api_key=token.token,
                deployment_name=self.filtered_model_config.get("model_id")
            )

        else:
            raise ValueError(f"Cannot find the specified platform: {platform}")


    def create_agent(self,agent_data):
        # Determine the appropriate llm based on agent_data    
        self.model_initializer(agent_data)
        # Return the Agent object
        return Agent(
            role=agent_data["role"],
            goal=agent_data["goal"],
            backstory=agent_data["backstory"],
            verbose=self.global_config.VERBOSE_MODE,
            allow_delegation=agent_data.get("allowDelegation", True),
            max_iter=agent_data.get("maxIter", 15),
            llm=self.llm
        )
 
    def get_agents_from_tasks(self):
        agents = []
        agents_detailed_info = {}
        for task in self.metadata.get("tasks", []):
            agent_data = task.get("agent")
            if agent_data:
                agent_id = agent_data["sk"]
                if agent_id not in agents:
                    agent_object = self.create_agent(agent_data=agent_data)
                    agents_detailed_info["agent_" + str(agent_data["sk"])] = agent_object
                    agents.append(agent_object)
 
        return agents, agents_detailed_info