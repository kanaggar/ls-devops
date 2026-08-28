from datetime import datetime, timezone

from BusinessLogic.Config import AwsConfig , AwsDbConfig
from BusinessLogic.Translation.TranslationLogModel import TranslationLogModel
from DataAccess.AwsRepository import AwsRepository 


class AwsLogRepository(AwsRepository):
    def __init__(self, config: AwsConfig , db_config : AwsDbConfig) -> None:
        super().__init__(db_config)
        self.table = self.database.Table(config.LOG_TAB)

    def log(self, log_model) -> None:
        if isinstance(log_model, TranslationLogModel):
            response = self.table.put_item(
                Item={
                    "model": log_model.model,
                    "ts": str(datetime.now(timezone.utc)),
                    "username": log_model.user,
                    "created_by": log_model.created_by,
                    "document_mime_type": log_model.document_mime_type,
                    "target_language": log_model.target_language,
                    "scope": log_model.scope,
                })
        else:    
            response = self.table.put_item(
                Item={
                    "model": log_model.model,
                    "ts": str(datetime.now(timezone.utc)),
                    "group": log_model.group,
                    "uuid": log_model.session_id,
                    "username": log_model.user,
                    "config": (f"\"max_tokens_to_sample\":{log_model.max_tokens},\"temperature\":{log_model.temperature},"
                            f"\"top_k\":{log_model.top_k},\"top_p\":{log_model.top_p},\"stop_sequences\":{log_model.stop_sequences}"),
                    "answer": log_model.answer,
                    "question": log_model.question,
                    "kb_index": log_model.kb_index,
                    "kb_name": log_model.kb_name,
                    "created_by": log_model.created_by,
                    "token_count": log_model.token_count,
                    "scope": log_model.scope
                })
        
        return response
