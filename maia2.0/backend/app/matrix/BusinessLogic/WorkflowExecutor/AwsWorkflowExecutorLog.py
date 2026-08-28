from datetime import datetime, timezone

class AwsWorkflowExecutorLog:
    def __init__(
        self,
        workflows_log_tbl
    ) -> None:
        self.workflows_log_tbl = workflows_log_tbl

    def log_to_db(self, group, sessionId, userId, createdBy):
        try:
            self.workflows_log_tbl.table.put_item(Item={
            'grp': group,
            "ts": str(datetime.now(timezone.utc)),
            'sessionId': sessionId,
            'userId': userId,
            'createdBy': createdBy,
        })
        except Exception as e:
            print(f"Failed to log entry: {e}")
