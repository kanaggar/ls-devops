from typing import Optional
from pydantic import BaseModel

class UploadDetailsRequestBody(BaseModel):
    userId : str
    department : Optional[str] = None
    knowledgeBaseName : Optional[str] = None
    references : list[str]   
    group : str
    category : str

