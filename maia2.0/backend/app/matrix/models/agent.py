import enum
from typing import List, Optional
from pydantic import BaseModel



class LlmInitializationModule:
    AWS_LLM_BEDROCK = "AwsLlmBedrock"
    AWS_LLM_CHAT_BEDROCK="AwsLlmChatBedrock"
    AZURE_LLM="AzureLlms"
    AWS_IMAGE_GENERATION_LLM="AwsImageGeneration"
    AZURE_IMAGE_GENERATION_LLM="AzureImageGeneration"


class AddAgentsRequestBody(BaseModel):
    name: str
    role: str
    goal: str
    userEmail: str
    backstory: str
    llm: Optional[str] = None
    maxIter: Optional[int] = 15
    allowDelegation: Optional[bool] = True
    functionCallingLlm: Optional[str] = None
    tools: Optional[list[str]] = []
    itemType: str = "agent"
    group: str
    createdBy: str


class UpdateAgentRequestBody(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    userEmail: Optional[str] = None
    goal: Optional[str] = None
    backstory: Optional[str] = None
    llm: Optional[str] = None
    maxIter: Optional[int] = None
    allowDelegation: Optional[bool] = None
    functionCallingLlm: Optional[str] = None
    tools: Optional[list[str]] = []
    itemType: str = "agent"
    group: str
    updatedBy: str
