class TranslationLogModel:
    def __init__(
        self,
        user: str,
        created_by: str,
        document_mime_type: str,
        target_language: str,
        scope: str = None,
    ) -> None:
        # This model string doesn't do anything
        # I added it because model is the partition key in our log table, so I didn't want to leave it empty.
        self.model = "google-translate"
        self.user = user
        self.created_by = created_by
        self.document_mime_type = document_mime_type
        self.target_language = target_language
        self.scope = scope
