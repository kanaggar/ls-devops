from abc import ABC, abstractmethod
from DataAccess.KnowledgeBase.KnowledgeBase import DocumentKnowledgeBase

class KnowledgeBaseService(ABC):
    def __init__(self, index_repository) -> None:
        self.index_repository = index_repository

    @abstractmethod
    def create(self, index_name: str, department , documents: list) -> None:
        pass

    @abstractmethod
    def delete(self, knowledge_base: DocumentKnowledgeBase) -> None:
        pass
