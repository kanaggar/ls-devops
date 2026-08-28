import json
import time
import urllib.request
from jose import jwt, jwk
from jose.utils import base64url_decode
from fastapi import Header, HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
import logging
from utils.constant import MESSAGES
from core.events import global_configs


class OktaPublicKeyCache:
    _keys = None

    @classmethod
    def get_public_keys(cls, force_refresh=False):
        if cls._keys is None or force_refresh:
            global_config = global_configs.get("global_config_container")
            try:
                with urllib.request.urlopen(global_config.app_config.JWKS_URI) as response:
                    cls._keys = json.loads(response.read())
            except Exception as e:
                logging.error(f"Error fetching Okta public keys: {str(e)}")
                cls._keys = None
        return cls._keys


class TokenAuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, excluded_paths: list[str] = None):
        super().__init__(app)
        self.excluded_paths = excluded_paths or []
        self.app = app

    async def dispatch(self, request: Request, call_next):
    
        global_config = global_configs.get("global_config_container")
        
        if request.method == "OPTIONS":
            response = JSONResponse(status_code=200, content={})
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Methods"] = "*"
            response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            return response

        bearer = MESSAGES['BEARER']

        authorization = request.headers.get('Authorization')

        if request.url.path in self.excluded_paths:
            return await call_next(request)

        if not authorization:
            return JSONResponse(status_code=401, content={"detail": MESSAGES['TOKEN_MISSING']})

        if not authorization.startswith(bearer):
            return JSONResponse(status_code=401, content={"detail": MESSAGES['INVALID_TOKEN_FORMAT']})

        try:
            token = authorization[len(bearer):]
            headers = jwt.get_unverified_header(token)
            kid = headers.get('kid')

            jwks = OktaPublicKeyCache.get_public_keys()

            if not jwks:
                OktaPublicKeyCache.get_public_keys(force_refresh=True)
                jwks = OktaPublicKeyCache.get_public_keys()
                if not jwks:
                    return JSONResponse(status_code=401, content={"detail": MESSAGES['ERROR_FETCHING_PUBLIC_KEYS']})

            key = next((k for k in jwks['keys'] if k['kid'] == kid), None)
            if not key:
                return JSONResponse(status_code=401, content={"detail": MESSAGES['INVALID_TOKEN']})

            public_key = jwk.construct(key)
            message, encoded_signature = token.rsplit('.', 1)
            decoded_signature = base64url_decode(encoded_signature.encode('utf-8'))

            if not public_key.verify(message.encode('utf-8'), decoded_signature):
                return JSONResponse(status_code=401, content={"detail": MESSAGES['INVALID_TOKEN']})

            decoded_payload = jwt.decode(
                token, key=public_key, audience=global_config.app_config.AUDIENCE, issuer=global_config.app_config.ISSUER
            )

            current_time = int(time.time())
            if 'exp' in decoded_payload and decoded_payload['exp'] < current_time:
                return JSONResponse(status_code=401, content={"detail": MESSAGES['TOKEN_EXPIRED']})

            response = await call_next(request)
            return response

        except Exception as e:
            logging.error(f"Token validation error: {str(e)}")
            return JSONResponse(status_code=401, content={"detail": MESSAGES['INVALID_TOKEN']})
