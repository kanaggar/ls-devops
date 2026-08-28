import uuid

from BusinessLogic.Config import AwsConfig , AwsDbConfig
from DataAccess.AwsRepository import AwsRepository
from DataAccess.FileUploads.FileUploadsRepository import FileUploads


class AwsFileUploadsRepository(AwsRepository):
    def __init__(self, config: AwsConfig , db_config : AwsDbConfig) -> None:
        super().__init__(db_config)
        self.table = self.database.Table(config.SESSION_TAB)

    def create_session_record(self, dpt: str, category: str, group , fileName = None) -> None:
        id = str(uuid.uuid4())
        response = self.table.put_item(
            Item={
                "id": id,
                "fileName": fileName,
                "dpt": dpt,
                "grp": group,
                "status" : "in-progress",
                "category" : category
            }
        )
        if response.get("ResponseMetadata").get("HTTPStatusCode") == 200:
            return id
        else:
            None

    def delete_session_record(self, index_name: str) -> None:
        self.table.delete_item(
            Key={
                "idxname": index_name
            }
        )

    def get_session_by_id(self, session_id: str) -> FileUploads:
        response = self.table.get_item(
            Key={
                "id": session_id
            }
        )
        item = response.get('Item')
        if not item:
            return None
        return item
    
    def update_session_status(self, session_id: str, new_status: str):
        response = self.table.update_item(
            Key={
                "id": session_id
            },
            UpdateExpression="set #st = :s",
            ExpressionAttributeNames={
                "#st": "status"
            },
            ExpressionAttributeValues={
                ":s": new_status
            }
        )
        if response.get("ResponseMetadata").get("HTTPStatusCode") == 200:
            return session_id
        else:
            None
