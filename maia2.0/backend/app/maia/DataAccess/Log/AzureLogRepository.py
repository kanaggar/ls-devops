from datetime import datetime, timezone
from kink import inject

from BusinessLogic.Config import AzureConfig
from DataAccess.AzureRepository import AzureRepository
from DataAccess.Log.LogModel import LogModel


@inject
class AzureLogRepository(AzureRepository):
    def __init__(self, config: AzureConfig) -> None:
        super().__init__()
        self.container = self.database.get_container_client(config.LOG_TAB)

    def log(self, log_model: LogModel) -> None:
        self.container.upsert_item(
            body={
                "id": self.get_random_uuid(),
                "model": log_model.model,
                "ts": str(datetime.now(timezone.utc)),
                "uuid": log_model.session_id,
                "username": log_model.user.username,
                "version": log_model.version,
                "config": (f"\"max_tokens_to_sample\":{log_model.max_tokens},\"temperature\":{log_model.temperature},"
                           f"\"top_k\":{log_model.top_k},\"top_p\":{log_model.top_p},\"stop_sequences\":{log_model.stop_sequences}"),
                "answer": log_model.answer,
                "question": log_model.question,
                "kb_department": log_model.kb_department,
                "kb_group": log_model.kb_group,
                "kb_index": log_model.kb_index,
                "kb_name": log_model.kb_name
            })
