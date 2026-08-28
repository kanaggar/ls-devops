from pydantic import BaseModel

class TranslateDocumentRequestBody(BaseModel):
    userId: str
    createdBy: str
    targetLanguage: str
    document: str