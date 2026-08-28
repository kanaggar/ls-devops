from DataAccess.AzureRepository import AzureRepository


class AzureConfigRepository(AzureRepository):
    def __init__(self, table_name: str) -> None:
        super().__init__()
        self.container = self.database.get_container_client(table_name)

    def get_config(self) -> dict[str]:
        items = self.container.read_all_items()
        return {item['key']: item['val'] for item in items}
