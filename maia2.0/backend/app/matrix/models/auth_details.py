from ast import Dict
from typing import Optional

from pydantic import BaseModel, Field

class AuthDetailsRequestBody(BaseModel):
    code:str
    state:str
