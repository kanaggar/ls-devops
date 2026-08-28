from fastapi import FastAPI,Request
from fastapi.middleware.cors import CORSMiddleware

import os
from api.routes.api import router as api_router
from middlewares.authenticate import TokenAuthMiddleware
from core.errors import (
    GenericException
)
from core.events import create_start_app_handler
from core.app_config import DEBUG, PROJECT_NAME, VERSION
from fastapi.responses import JSONResponse


def get_application() -> FastAPI:
    application = FastAPI(title=PROJECT_NAME, debug=DEBUG, version=VERSION)
    origins = ["*"]
    application.add_middleware(CORSMiddleware,allow_origins = origins , allow_headers = ["*"],allow_methods =  ["*"], allow_credentials = True)
    # Temporary fix - comment the below line of code if running the app locally 
    application.add_middleware(TokenAuthMiddleware, excluded_paths=["/health"])
    application.include_router(api_router)
    pre_load = True
    if pre_load:
        application.add_event_handler('startup', create_start_app_handler(application))
    return application

app = get_application()



@app.exception_handler(GenericException)
async def generic_exception_handler(request: Request, exc: GenericException):
    return JSONResponse(
        status_code=exc.status_code,
        content={'error': exc.message},
    )

