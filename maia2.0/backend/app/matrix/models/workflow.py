from enum import Enum
from typing import List, Optional

from pydantic import BaseModel


class LanguageEnum(str, Enum):
    en = "English"
    fr = "French"
    es = "Spanish"
    de = "German"


class Process(str, Enum):
    SEQUENTIAL = "sequential"
    HIERARCHICAL = "hierarchical"


class ManagerLlm(str, Enum):
    GPT_35_TURBO = "gpt-35-turbo"
    GPT_35_TURBO_16K = "gpt-35-turbo-16k"
    GPT_4 = "gpt-4"
    GPT_4_32K = "gpt-4-32k"
    CLAUDE = "Claude"


class FunctionCallingLLm(str, Enum):
    GPT_35_TURBO = "gpt-35-turbo"
    GPT_35_TURBO_16K = "gpt-35-turbo-16k"
    GPT_4 = "gpt-4"
    GPT_4_32K = "gpt-4-32k"
    CLAUDE = "Claude"


class AddWorkflowRequestBody(BaseModel):
    name: str
    tasks: list[dict[str, str]]
    userEmail: str
    process: Optional[Process] = Process.SEQUENTIAL
    managerLlm: Optional[ManagerLlm] = ManagerLlm.CLAUDE
    functionCallingLlm: Optional[ManagerLlm] = FunctionCallingLLm.CLAUDE
    config: Optional[dict] = {}
    language: Optional[LanguageEnum] = LanguageEnum.en
    fullOutput: Optional[bool] = False
    group: str
    createdBy: str


class UpdateWorkflowRequestBody(BaseModel):
    name: Optional[str] = None
    userEmail: Optional[str] = None
    tasks: list[dict[str, str]] = None
    process: Optional[Process] = None
    managerLlm: Optional[ManagerLlm] = None
    functionCallingLlm: Optional[ManagerLlm] = None
    config: Optional[dict] = None
    language: Optional[LanguageEnum] = None
    fullOutput: Optional[bool] = None
    group: str
    updatedBy: str
