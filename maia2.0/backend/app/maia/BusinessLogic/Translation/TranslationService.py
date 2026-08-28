import base64
import json
from google.cloud import translate_v3beta1 as translate
from google.oauth2 import service_account

from BusinessLogic.Config import AwsConfig
from BusinessLogic.Constants import ConversationScope
from BusinessLogic.Translation.TranslationLogModel import TranslationLogModel


class TranslationService:
    def __init__(self, config: AwsConfig, json_credentials: str) -> None:
        self.location = config.GOOGLE_PROJECT_LOCATION
        self.project_id = config.GOOGLE_PROJECT_ID
        json_credentials = json.loads(json_credentials, strict=False)
        credentials = service_account.Credentials.from_service_account_info(json_credentials)

        self.client = translate.TranslationServiceClient(credentials=credentials)
        self.parent = f'projects/{self.project_id}/locations/{self.location}'

    def translate_document(
        self,
        document_content: str,
        target_language_code: str,
        user_id: str,
        created_by: str,
        global_config,
    ) -> translate.TranslationServiceClient:
        document_data_url = document_content.split(',')

        data_url_declaration = document_data_url[0]
        mime_type = data_url_declaration[5:-7]

        document_base64 = document_data_url[1]
        document_binary = base64.b64decode(document_base64)

        response = self.client.translate_document(
            request={
                'parent': self.parent,
                'target_language_code': target_language_code,
                'document_input_config': {
                    "content": document_binary,
                    "mime_type": mime_type
                }
            }
        )

        translated_document_binary = response.document_translation.byte_stream_outputs[0]
        translated_document_base64 = base64.b64encode(translated_document_binary).decode("utf-8")
        translated_document_data_url = f'data:{response.document_translation.mime_type};base64,{translated_document_base64}'

        self.log(
            user_id,
            created_by,
            mime_type,
            target_language_code,
            ConversationScope.TRANSLATION,
            global_config,
        )

        return translated_document_data_url

    def get_supported_languages(self) -> json:
        response = self.client.get_supported_languages(
            display_language_code="en",
            parent=self.parent
        )

        return self.__convert_languages_response_to_json(response)

    def __convert_languages_response_to_json(self, response) -> json:
        languages = []

        for language in response.languages:
            is_duplicate = languages and languages[-1]['displayName'] == language.display_name
            if is_duplicate:
                continue

            languages.append({
                "displayName": language.display_name,
                "languageCode": language.language_code
            })

        return json.dumps(languages)
    
    def log(self,
            user_id: str,
            created_by: str,
            document_mime_type: str,
            target_language: str,
            scope: str,
            global_config,
        ) -> None:
        log_model = TranslationLogModel(
            user=user_id,
            created_by=created_by,
            document_mime_type=document_mime_type,
            target_language=target_language,
            scope=scope
        )
        global_config.factory.create_log_repository().log(log_model)
