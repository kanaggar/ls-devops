from typing import Literal, Optional
from pydantic import BaseModel


class BaseRequestBody(BaseModel):
    userId: str
    department: str
    sessionId: str
    taskId: str

class MatrixSignedUrlRequestBody(BaseRequestBody):
    fileName: str
    fileType: str

class S3ResourceRequest(BaseRequestBody):
    scope: Literal['input', 'output']
    fileName: Optional[str]