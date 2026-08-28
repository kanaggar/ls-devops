from BusinessLogic.Config import AwsConfig, AwsDbConfig
from DataAccess.AwsRepository import AwsRepository
from DataAccess.KnowledgeBase.KnowledgeBase import KnowledgeBase, KnowledgeBaseFactory


class AwsKnowledgeBaseRepository(AwsRepository):
    def __init__(self, config: AwsConfig, db_config: AwsDbConfig) -> None:
        super().__init__(db_config)
        self.table = self.database.Table(config.KB_IDX_TAB)
        self.grp_table = self.database.Table(config.GRP_TAB)

    def create_knowledge_base(self, idx: str, idxname: str, group, default: bool) -> None:
        self.table.put_item(
            Item={
                "idx": idx,
                "idxname": idxname,
                "grp": group,
                "typ": "Documents",
                "default": default,
            }
        )

    def delete_knowledge_base(self, index_name: str) -> None:
        self.table.delete_item(Key={"idxname": index_name})

    def get_knowledge_bases(self, group_names: list) -> list[KnowledgeBase]:
        group_names = group_names.split(",")
        groups = self.grp_table.scan()["Items"]
        knowledge_bases = self.table.scan()["Items"]
        filtered_knowledge_bases = []
        
        for kb in knowledge_bases:
            if kb["grp"] in group_names:
                for group in groups:
                    if group["grp"] in kb["grp"]:
                        kb["grp_kb"] = [group.get("grp-kb")]
                filtered_knowledge_bases.append(kb)
        return KnowledgeBaseFactory.create(filtered_knowledge_bases)

    def get_sql_details(self, idx_name: str):
        filtered_knowledge_bases = self.table.get_item(Key={"idxname": idx_name})
        kb = []
        kb.append(filtered_knowledge_bases.get("Item"))

        return KnowledgeBaseFactory.create(kb)
