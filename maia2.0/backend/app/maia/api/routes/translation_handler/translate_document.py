from core.errors import GenericException
from core.events import global_configs
from fastapi import APIRouter, Response
from loguru import logger
from models.translation import TranslateDocumentRequestBody
from utils.constant import ROUTER_DESCRIPTION, MESSAGES

router = APIRouter()

@router.post(
    '/maia/translation',
    name='Translate document',
    description=ROUTER_DESCRIPTION["TRANSLATE_DOCUMENT_DESC"]
)
async def translate_document(request: TranslateDocumentRequestBody, response: Response):
    try:
        global_config = global_configs.get("global_config_container")
        translation_service = global_config.translation_service
        translated_document = translation_service.translate_document(request.document, request.targetLanguage, request.userId, request.createdBy, global_config)
        response.status_code = 200
        return translated_document
    except Exception as e:
        if str(e).startswith("400 Exceed the maximum PDF page support."):
            raise GenericException(status_code=400, message=MESSAGES['TRANSLATION_PDF_PAGE_LIMIT_EXCEEDED_ERROR']) from e

        logger.error(f"Exception in /translation: {e}")
        raise GenericException(status_code=404, message=f"Translate Document API Error: {e}") from e
