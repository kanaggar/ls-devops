from ast import Dict
from typing import Optional

from pydantic import BaseModel, Field

class AddToolsRequestBody(BaseModel):
    name: str
    userEmail :str
    description: str
    parameters:  Optional[dict] = {}
    type : str
    location :  str
    createdBy: str

class UpdateToolsRequestBody(BaseModel):
    userEmail : Optional[str] = None
    name: Optional[str] = None 
    description: Optional[str] = None
    parameters:  Optional[dict] = None
    type : Optional[str] = None
    location :  Optional[str] = None
    updatedBy: str

