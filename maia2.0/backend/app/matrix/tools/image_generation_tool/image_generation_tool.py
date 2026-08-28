import json
import boto3
import base64
from io import BytesIO

import botocore.exceptions
from botocore.config import Config as Signature
from openai import AzureOpenAI
from azure.identity import ClientSecretCredential
from crewai_tools import BaseTool

from models.agent import LlmInitializationModule
from utils.constant import Platform, S3WorkflowSessionRootFolder, S3WorkflowSessionScope


class ImageGenerationTool(BaseTool, extra="allow"):
    name: str = "ImageGenerationTool"
    description: str = "Generates an image based on the prompt and returns it."

    def __init__(self, agent_llm, task_id, session_id, user_id, group, config=None, global_config=None):
        super().__init__()
        self.llm = agent_llm
        self.task_id = task_id
        self.session_id = session_id
        self.config = config
        self.global_config = global_config
        self.user_id = user_id
        self.group = group
        
        # Find platform for the agent's llm
        self.llm_platform = None
        for model_config in self.global_config.model_configs_list:
            if model_config.get(self.llm):
                self.llm_platform = model_config[self.llm]["platform"]

    def _run(self, prompt) -> str:
        if self.llm_platform == Platform.AZURE:
            image_base64 = self.run_dalle(prompt)
        else:
            image_base64 = self.run_stable_diffusion(prompt)
        
        image_location = self.upload_image_base64_to_s3(image_base64)
        return image_location
    
    def run_dalle(self, prompt):
        model_config = self.filter_model_config(
            self.llm_platform,
            LlmInitializationModule.AZURE_IMAGE_GENERATION_LLM
        )
        token = self.authenticate_azure(model_config.get('credential_endpoint_url'))

        dalle_client = AzureOpenAI(
            api_version=model_config.get('openai_api_version'),
            api_key=token.token,
            azure_endpoint=f"https://{model_config.get('openai_api_base')}.openai.azure.com/",
            azure_deployment=model_config.get('model_id'),
        )
        
        result = dalle_client.images.generate(
            prompt=prompt,
            n=1,
            size="1024x1024",
            style="vivid",
            quality="standard",
            response_format="b64_json"
        )

        json_response = json.loads(result.model_dump_json())
        image_base64 = json_response["data"][0]["b64_json"]
        return image_base64
    
    def run_stable_diffusion(self, prompt):
        model_config = self.filter_model_config(
            self.llm_platform,
            LlmInitializationModule.AWS_IMAGE_GENERATION_LLM
        )
        body = {
            "text_prompts": [{"text": prompt}],
            "width": 1024,
            "height": 1024,
            "cfg_scale": 7,
            "style_preset": "3d-model",
        }
        try:
            bedrock_client = boto3.client(
                service_name=self.config.BEDROCK_SERVICE,
                endpoint_url=self.config.BEDROCK_ENDPOINT_URL,
                region_name=self.config.REGION
            )
            result = bedrock_client.invoke_model(
                modelId=model_config.get("model_id"),
                body=json.dumps(body)
            )
            
            json_response = json.loads(result["body"].read())
            image_base64 = json_response["artifacts"][0]["base64"]
            
            return image_base64
        
        except botocore.exceptions.ClientError as error:
            if "invalid_prompts" in error.response["Error"]["Message"]:
                return "ERROR: Please modify the prompt because it contains filtered words"
            return error

    def authenticate_azure(self, credential_endpoint_url):
        default_credentials = ClientSecretCredential(self.global_config.azure_credentials.get("azure_tenant_id"), self.global_config.azure_credentials.get("azure_client_id"), self.global_config.azure_credentials.get("azure_client_secret"))
        token = default_credentials.get_token(credential_endpoint_url)
        return token
    
    def filter_model_config(self, platform, model_class):
        """
        Returns the model_config from the model_configs_list filtered by platform and class.
        """
        for model_config in self.global_config.model_configs_list:
            for value in model_config.values():
                if value.get("platform") == platform and value.get("class") == model_class:
                    return value
    
    def upload_image_base64_to_s3(self, base64_string):
        file_path = f"{S3WorkflowSessionRootFolder.WORKFLOW_SESSIONS_PATH}/{self.group}/{self.user_id}/{self.session_id}/{S3WorkflowSessionScope.OUTPUT}/generated-image-{self.task_id}.jpg"
        
        try:
            s3_client = boto3.client(
                "s3",
                region_name=self.global_config.app_config.REGION,
                config=Signature(signature_version="s3v4")
            )
            image_data = base64.b64decode(base64_string)
            file_obj = BytesIO(image_data)
            s3_client.upload_fileobj(file_obj, self.config.DOCUMENT_BUCKET, file_path)
            
            return file_path
            
        except Exception as e:
            return f"Error uploading {file_path} to S3: {str(e)}"
