from typing import Optional
from pydantic import BaseModel

class KBSignedUrlRequestBody(BaseModel):
    sessionId : Optional[str] = None
    userId : Optional[str] = None
    group : Optional[str] = None
    knowledgeBaseName : Optional[str] = None
    fileName : str
    contentType : Optional[str] = None
    category : str
    scope: str
    