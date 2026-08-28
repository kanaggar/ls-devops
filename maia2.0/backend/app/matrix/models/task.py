from typing import List, Optional

from pydantic import BaseModel, Field


class AddTaskRequestBody(BaseModel):
    name: str
    description: str
    agentId: str
    agentName: str
    userEmail: str
    expectedOutput: str
    context: Optional[list[str]] = []
    tools: Optional[list[dict[str, str]]] = []
    asyncExecution: Optional[bool] = False
    outputJson: Optional[dict[str, str]] = {}
    outputPydantic: Optional[dict[str, str]] = {}
    outputFile: Optional[bool] = False
    callback: Optional[bool] = False
    group: str
    createdBy: str


class TaskUpdateRequestBody(BaseModel):
    name: Optional[str] = None
    userEmail: Optional[str] = None
    description: Optional[str] = None
    agentId: Optional[str] = None
    agentName: Optional[str] = None

    expectedOutput: Optional[str] = None
    context: Optional[list[str]] = None
    outputJson: Optional[dict[str, str]] = None
    tools: Optional[list[dict[str, str]]] = None
    asyncExecution: Optional[bool] = False
    outputJson: Optional[dict[str, str]] = None
    outputPydantic: Optional[dict[str, str]] = None
    outputFile: Optional[bool] = None
    group: str
    updatedBy: str
