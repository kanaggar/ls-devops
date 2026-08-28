from pydantic import BaseModel
from typing import Dict, Optional

class ExecuteWorkFlowRequestBody(BaseModel):
    metadata: Dict
    sessionId: str
    group: str
    updatedBy: str
    userId: str