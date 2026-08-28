MESSAGES = {
    "OPEN_SEARCH_AUTHENTICATION_ERROR" : "Error occurred while authenticating to opensearch",
    "OPEN_SEARCH_AUTHORIZATION_ERROR" : "Error occurred while authorizing to opensearch",
    "OPEN_SEARCH_CONNECTION_ERROR" : "Error connecting to opensearch",
    "OPEN_SEARCH_INDEX_NOT_FOUND" : "Specified index does not exist",
    "DATABASE_OPERATION_FAILURE": "Error occurred during a database operation",
    "SERVER_ERROR": "An unexpected server error occurred",
    "S3_ERROR": "Error occurred while generating signed url",
    "ACCESS_DENIED_ERROR" : "Authentication error",
    "EXPIRED_TOKEN_ERROR" : "Access token expired",
    "INVALID_UUID": "Invalid UUID",
    'ERROR_FETCHING_PUBLIC_KEYS' : 'Error fetching public keys:',
    'BEARER': 'Bearer ',
    'TOKEN_MISSING': 'Token is missing.',
    'INVALID_TOKEN_FORMAT': 'Invalid Token Format',
    'NO_PUBLIC_KEYS': 'Failed to fetch public keys',
    'INVALID_TOKEN': 'Invalid Token',
    'TOKEN_EXPIRED': 'Token has expired',
    "TRANSLATION_PDF_PAGE_LIMIT_EXCEEDED_ERROR": "PDF file translation is limited up to 20 pages per document. Please provide a smaller PDF file."
}

ROUTER_DESCRIPTION = {
    "CREATE_KNOWLEDGE_BASE_DESC": """
        This route is used to create knowledge bases in AWS OpenSearch, which can later be utilized for chat interactions by retrieving relevant data.
    """,
    "DELETE_KNOWLEDGE_BASE_DESC": """
        This route is used to delete existing knowledge bases, including in-session knowledge bases.
    """,
    "GET_KB_FILES_LIST_DESC": """
        This route is used to fetch the list of file names that were used to create a knowledge base.
    """,
    "GET_KB_LIST_DESC": """
        This route is used to fetch all the knowledge bases available for a particular group.
    """,
    "VALIDATE_INDEX_NAME_DESC": """
        This route is used to check whether the knowledge base name provided by the user already exists before creating a new knowledge base.
    """,
    "GET_TRANSLATION_LANGUAGES_DESC": """
        This route is used to fetch the available translation languages for a translation service.
    """,
    "TRANSLATE_DOCUMENT_DESC": """
        This route is used to translate a document based on the specified language.
    """,
    "CREATE_UPLOAD_RECORD_DESC": """
        This route is used to create a record in the database for knowledge bases and in-session knowledge bases, which is later used to track the status of the process.
    """,
    "GET_UPLOAD_RECORD_DESC": """
        This route is used to fetch a single upload record by its ID.
    """,
    "CONVERSATION_DESC": """
        This route is used to initiate conversations with LLMs, knowledge bases, in-session knowledge bases, and perform internet searches.
    """,
    "GET_MODEL_CONFIG_DESC": """
        This route is used to fetch the model configurations defined in the database.
    """,
    "PRE_SIGNED_URL_DESC": """
        This route is used to generate an AWS S3 pre-signed URL, which can later be used for file uploads to S3.
    """,
    "USER_DETAILS_DESC": """
        This route is used to decode Okta ID and access tokens to retrieve user information.
    """,
    "HEALTH_DESC": """
        This route is used to check the health of the application.
    """
}
