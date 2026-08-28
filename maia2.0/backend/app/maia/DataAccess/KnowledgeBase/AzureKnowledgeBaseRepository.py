from kink import inject
from BusinessLogic.Config import AzureConfig
from DataAccess.AzureRepository import AzureRepository
from DataAccess.KnowledgeBase.KnowledgeBase import KnowledgeBase, KnowledgeBaseFactory


@inject
class AzureKnowledgeBaseRepository(AzureRepository):
    def __init__(self, config: AzureConfig) -> None:
        super().__init__()
        self.container = self.database.get_container_client(config.KB_IDX_TAB)

    def create_knowledge_base(self, idx: str, idxname: str, department) -> None:
        self.container.upsert_item(
            body={
                "id": self.get_random_uuid(),
                "idx": idx,
                "idxname": idxname,
                "dpt": department.name,
                "grp": department.group,
                "typ": "Documents"
            }
        )

    def delete_knowledge_base(self, knowledge_base: KnowledgeBase) -> None:
        self.container.delete_item(
            item=knowledge_base.id,
            partition_key=knowledge_base.index_name
        )

    def get_knowledge_bases(self) -> list[KnowledgeBase]:
        knowledge_bases = self.container.read_all_items()

        return KnowledgeBaseFactory.create(knowledge_bases)
    
    def get_knowledge_base(self, idx: str) -> KnowledgeBase:
        knowledge_bases = self.get_knowledge_bases()
        
        for knowledge_base in knowledge_bases:
            if knowledge_base.index == idx:
                return knowledge_base

        return None
