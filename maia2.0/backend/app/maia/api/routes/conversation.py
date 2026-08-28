import time
from fastapi import APIRouter, Response
from loguru import logger
from fastapi.responses import StreamingResponse
from BusinessLogic.Utils import EXCEL_MIME_TYPE
from core.errors import GenericException
from botocore.exceptions import EventStreamError
from utils.constant import MESSAGES, ROUTER_DESCRIPTION
from core.events import global_configs
from models.conversation import ConversationRequestBody
from opensearchpy.exceptions import (
    AuthenticationException,
    AuthorizationException,
    NotFoundError,
)
from BusinessLogic.LlmParameters import LlmParametersFactory
from BusinessLogic.Helpers.ModelConfigHelper import filter_model_config
from BusinessLogic.Constants import ConversationScope

router = APIRouter()


@router.post(
    "/maia/conversation",
    name="conversation",
    description=ROUTER_DESCRIPTION["CONVERSATION_DESC"]
)
async def conversation(request: ConversationRequestBody, response: Response):
    try:
        # Handle empty index name, because it makes opensearch return all documents from the index
        if request.scope == ConversationScope.KNOWLEDGE_BASE and request.overrides.get("KB_IDX") == "":
            raise NotFoundError(404, "", {})
        
        global_config = global_configs.get("global_config_container")
        filtered_model_config = filter_model_config(
            global_config.model_configs_list, request
        )
        secrets_manager = global_config.secrets_manager
        llm_parameters = LlmParametersFactory(
            filtered_model_config, global_config.app_config
        ).create(request.overrides, global_config)
        llm_service = global_config.factory.create_llm_service(secrets_manager)

        max_retries = 5
        for attempt in range(max_retries):
            try:
                if (
                    request.scope == ConversationScope.INTERNET_SEARCH
                    or request.scope == ConversationScope.DATABASE
                    or (
                        request.scope ==ConversationScope.IN_SESSION
                        and request.overrides.get("contentType") == EXCEL_MIME_TYPE
                    )
                    or request.scope == ConversationScope.IMAGE_GENERATION
                ):
                    return await llm_service.invoke_model_non_stream(
                        global_config,
                        llm_parameters,
                        request.overrides,
                        request.message.chatHistory,
                        request.message.query,
                        request.scope,
                        request.userId,
                        request,
                    )
                return StreamingResponse(
                    llm_service.invoke_model(
                        global_config,
                        llm_parameters,
                        request.overrides,
                        request.message.chatHistory,
                        request.message.query,
                        request.scope,
                        request.userId,
                        request,
                    ),
                    media_type="text/plain",
                )

            except EventStreamError as e:
                logger.error(f"Attempt {attempt + 1} failed: {e}")
                if attempt < max_retries - 1:
                    time.sleep(3)
                else:
                    logger.error("Max retries reached. Raising exception.")
                    raise

    except AuthenticationException as e:
        logger.error(f"Exception in /conversation: {str(e)}")
        raise GenericException(
            message=MESSAGES["OPEN_SEARCH_AUTHENTICATION_ERROR"] + " " +  str(e),
            status_code=401,
        ) from e

    except NotFoundError as e:
        logger.error(f"Exception in /conversation: {str(e)}")
        raise GenericException(
            message=f"{MESSAGES['OPEN_SEARCH_INDEX_NOT_FOUND']}: {e}", status_code=404
        ) from e

    except AuthorizationException as e:
        logger.error(f"Exception in /conversation: {str(e)}")
        raise GenericException(
            message=MESSAGES["OPEN_SEARCH_AUTHORIZATION_ERROR"] + " " + str(e),
            status_code=403,
        ) from e

    except Exception as e:
        logger.error(f"Exception in /conversation: {str(e)}")
            # Check if the exception message contains "google api limit exceeded"
            # google-search wrapper doesn't provide an exception for this case.
        if "Quota exceeded for quota metric" in str(e):
            raise GenericException(
                message="Google-Search API limit exceeded. Please try again later.", status_code=429
            ) from e
        else:
            raise GenericException(
                message=MESSAGES["SERVER_ERROR"] + " " + str(e), status_code=500
            ) from e
