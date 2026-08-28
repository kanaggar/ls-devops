from kink import inject
from langchain.vectorstores.azuresearch import AzureSearch

from BusinessLogic.Config import AzureConfig


@inject
class AzureDocumentRetriever:
    def __init__(self, embeddings, azure_search_key, index, config: AzureConfig) -> None:
        self.vector_search = AzureSearch(
            azure_search_endpoint=config.SEARCH_ENDPOINT_URL,
            azure_search_key=azure_search_key,
            index_name=index,
            embedding_function=embeddings.embed_query
        )

    def get_vector_store_retriever(self, query, topK, score_threshold):
        return self.vector_search.as_retriever(search_type="similarity_score_threshold", search_kwargs={"k": topK, "score_threshold": score_threshold})
