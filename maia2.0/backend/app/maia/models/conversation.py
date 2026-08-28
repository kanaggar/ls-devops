from pydantic import BaseModel
from typing import Optional
class Message(BaseModel):
    query: str
    chatHistory: list[dict]
      
class ConversationRequestBody(BaseModel):
    message: Message
    scope: str
    overrides: dict
    userId : str
    sessionId : str
    group : str
    createdBy: str


