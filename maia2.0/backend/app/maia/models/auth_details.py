from pydantic import BaseModel

class AuthDetailsRequestBody(BaseModel):
    idToken:str
