import logging

from fastapi import APIRouter
from  core.errors import GenericException
from   models.health import (
    HealthResponse,
)

from   utils.constant import MESSAGES

router = APIRouter()

@router.get(
    '/health',
    name='health:get-data',
)
async def health():
    logging.info('HEALTH API CALLED')
    try:
        is_health = True
        return HealthResponse(status=is_health)
    except Exception as e:
        raise GenericException(status_code=404, message=MESSAGES['UNHEALTHY_HEALTH']) from e
