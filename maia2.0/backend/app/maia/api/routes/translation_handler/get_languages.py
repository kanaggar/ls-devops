from core.errors import GenericException
from core.events import global_configs
from fastapi import APIRouter, Response
from loguru import logger
from utils.constant import ROUTER_DESCRIPTION

router = APIRouter()

@router.get(
    '/maia/translation',
    name='Get transaltion languages',
    description=ROUTER_DESCRIPTION["GET_TRANSLATION_LANGUAGES_DESC"]
)
async def get_languages(response: Response):
    try:
        global_config = global_configs.get("global_config_container")
        translation_service = global_config.translation_service
        supported_languages = translation_service.get_supported_languages()
        response.status_code = 200
        return supported_languages
    except Exception as e:
        logger.error(f"Exception in /translation: {e}")
        raise GenericException(status_code=404, message=f"Translation API Error: {e}") from e
