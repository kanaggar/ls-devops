from DataAccess.AwsRepository import AwsRepository
import os

class AwsConfigRepository(AwsRepository):
    def __init__(self, table_name: str , config ) -> None:
        super().__init__(config)
        self.table = self.database.Table(table_name)

    def get_config(self) -> dict[str]:
        items = self.table.scan()['Items']
        return {item['key']: item['val'] for item in items}

