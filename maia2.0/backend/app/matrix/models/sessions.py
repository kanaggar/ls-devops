from ast import Dict
from typing import Optional

from pydantic import BaseModel, Field


class AddSessionsRequestBody(BaseModel):
    name: str
    userEmail: str
    userId: str
    workflowId: str
    workflowName: str
    group: str
    createdBy: str


class UpdateSessionsRequestBody(BaseModel):
    userEmail: Optional[str] = None
    name: Optional[str] = None
    workflowId: str
    workflowName: str
    group: str
    updatedBy: str
