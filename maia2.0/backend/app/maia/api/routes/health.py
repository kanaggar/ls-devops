from loguru import logger
from fastapi import APIRouter
from core.errors import GenericException
from models.health import (
    HealthResponse,
)
from utils.constant import MESSAGES, ROUTER_DESCRIPTION

router = APIRouter()

@router.get(
    '/',
    name='health',
    description=ROUTER_DESCRIPTION["HEALTH_DESC"]
)
async def health():
    logger.info('HEALTH API CALLED')
    try:
        is_health = True
        return HealthResponse(status=is_health)
    except Exception as e:
        logger.error(f"Exception: {str(e)}")
        raise GenericException(status_code=404, message=MESSAGES['UNHEALTHY_HEALTH']) from e
