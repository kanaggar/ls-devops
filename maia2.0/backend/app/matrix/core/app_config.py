import sys
import logging

from loguru import logger
from starlette.config import Config
from  core.logging import InterceptHandler

config = Config()

VERSION = '2.1.1'
DEBUG: bool = config('DEBUG', cast=bool, default=False)
PROJECT_NAME: str = config('PROJECT_NAME', default='maia-matrix')

# logging configuration
LOGGING_LEVEL = logging.DEBUG if DEBUG else logging.INFO
logging.basicConfig(
    handlers=[InterceptHandler(level=LOGGING_LEVEL)], level=LOGGING_LEVEL
)
logger.configure(handlers=[{'sink': sys.stderr, 'level': LOGGING_LEVEL, 'format': '[{level}] {time:YYYY-MM-DD HH:mm:ss}:  {name} [{function}()] - {message}'}])
