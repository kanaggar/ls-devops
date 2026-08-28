class GenericException(Exception):
    def __init__(self, message: str, status_code: int):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)

class InvalidUUIDException(GenericException):
    pass

class OpenAIServiceUnavailableException(GenericException):
    pass

class OpenAITimeOutException(GenericException):
    pass

class S3AccessDeniedException(GenericException):
    pass

class ResourceNotFoundInS3Exception(GenericException):
    pass
