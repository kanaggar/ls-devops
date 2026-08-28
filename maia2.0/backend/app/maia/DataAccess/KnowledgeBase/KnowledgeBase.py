from __future__ import annotations
from typing import Protocol


class KnowledgeBaseFactory:
    def create(filtered_knowledge_bases: list):
        knowledge_bases = []

        for knowledge_base in filtered_knowledge_bases:
            if "typ" not in knowledge_base.keys():
                continue

            if knowledge_base["typ"] == "Documents":
                knowledge_bases.append(DocumentKnowledgeBase(knowledge_base))
            elif knowledge_base["typ"] == "Database":
                knowledge_bases.append(SqlKnowledgeBase(knowledge_base))

        knowledge_bases.sort(
            key=lambda x: (x.group, x.__class__.__name__, x.index_name)
        )

        return knowledge_bases


class KnowledgeBase(Protocol):
    id: str
    index: str
    index_name: str
    department: str
    group: str
    typ: str
    default: bool
    grp_kb: list

    def __init__(self, item) -> None:
        self.id = item.get("id", None)
        self.index = item["idx"]
        self.index_name = item["idxname"]
        self.group = item["grp"]
        self.typ = item["typ"]
        self.default = item.get("default", False)
        self.grp_kb = item.get("grp_kb", [])


class DocumentKnowledgeBase(KnowledgeBase):
    def __init__(self, item):
        super().__init__(item)


class SqlKnowledgeBase(KnowledgeBase):
    few_shots: dict[str, str]
    connection_string_secret_id: str

    def __init__(self, item: str):
        super().__init__(item)
        self.few_shots = item["fewshots"]
        self.connection_string_secret_id = item["conn"]
