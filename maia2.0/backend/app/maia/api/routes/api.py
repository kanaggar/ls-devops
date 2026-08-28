from fastapi import APIRouter

from api.routes.knowledgebase_handler import (
    create_knowledgebase,
    get_knowledgebase,
    delete_knowledgebase,
    validate_index,
    get_kb_filesList
)
from api.routes.translation_handler import (
    translate_document,
    get_languages
)

from api.routes.uploads_data_handler import (
    create_upload_record,
    get_upload_record_by_id
)

from api.routes import (
    user_details,
    get_model_config,
    health,
    presigned_url,
    conversation
)

router = APIRouter()

router.include_router(health.router, tags=['health'])
router.include_router(create_knowledgebase.router, tags=['Knowledge Base'])
router.include_router(get_knowledgebase.router, tags=['Knowledge Base'])
router.include_router(get_kb_filesList.router, tags=['Knowledge Base'])
router.include_router(delete_knowledgebase.router, tags=['Knowledge Base'])
router.include_router(validate_index.router, tags=['Knowledge Base'])
router.include_router(conversation.router, tags=['conversation'])
router.include_router(presigned_url.router, tags=['Presigned Url'])
router.include_router(create_upload_record.router, tags=['Upload Records'])
router.include_router(get_upload_record_by_id.router, tags=['Upload Records'])
router.include_router(user_details.router, tags=['User Details'])
router.include_router(get_model_config.router, tags=['Get Model Configs'])
router.include_router(translate_document.router, tags=['Translation'])
router.include_router(get_languages.router, tags=['Translation'])

