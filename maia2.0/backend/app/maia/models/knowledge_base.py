
from typing import Optional
from pydantic import BaseModel

class CreateKBRequestBody(BaseModel):
    userId:str
    knowledgeBaseName:Optional[str] = None
    department : Optional[str] = None
    chunkSize : Optional[int] = 1000
    chunkOverlap : Optional[int] = 200
    references : str
    sessionId : str
    group : str
    category : str
    ocr: Optional[bool] = False
    default: Optional[bool] = False
    
class DeleteKBRequestBody(BaseModel):
    idxName: Optional[str]= None
    group: Optional[str]= None
    userId: Optional[str] = None
    sessionId: Optional[str] = None
    category: str         
