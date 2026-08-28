from azure.core.credentials import AzureKeyCredential
from azure.identity import DefaultAzureCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (  
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    SimpleField,
    SearchableField,
    SemanticConfiguration,
    SemanticPrioritizedFields,
    SemanticField,
    SemanticSearch,
    VectorSearch,
    VectorSearchProfile,
    HnswAlgorithmConfiguration,
)
from azure.storage.blob import BlobServiceClient
from azure.core.exceptions import ResourceNotFoundError
from kink import inject
from langchain_community.document_loaders import AzureBlobStorageContainerLoader
from langchain_openai import AzureOpenAIEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter

from BusinessLogic.Config import AzureConfig
from BusinessLogic.KnowledgeBase.KnowledgeBaseService import KnowledgeBaseService
from DataAccess.KnowledgeBase.AzureKnowledgeBaseRepository import AzureKnowledgeBaseRepository
from DataAccess.KnowledgeBase.KnowledgeBase import DocumentKnowledgeBase
from DataAccess.SecretsManager.SecretsManager import SecretsManager


@inject
class AzureKnowledgeBaseService(KnowledgeBaseService):
    def __init__(
            self,
            knowledge_base_repository: AzureKnowledgeBaseRepository,
            config: AzureConfig,
            secrets_manager: SecretsManager
        ) -> None:
        super().__init__(knowledge_base_repository)

        ACCOUNT_URL = config.BLOB_STORAGE_ENDPOINT_URL
        self.ENDPOINT = config.SEARCH_ENDPOINT_URL
        self.CONTAINER_NAME = config.DOCUMENT_CONTAINER
        default_credential = DefaultAzureCredential()
        token = default_credential.get_token(config.CREDENTIAL_ENDPOINT_URL)
        self.embeddings = AzureOpenAIEmbeddings(
            azure_endpoint=config.OPENAI_API_BASE,
            openai_api_version=config.OPENAI_API_VERSION,
            openai_api_key=token.token,
            openai_api_type=config.OPENAI_API_TYPE,
            model=config.EMBEDDINGS_MODEL,
            deployment=config.EMBEDDINGS_DEPLOYMENT,
        )
        self.directory_loader = AzureBlobStorageContainerLoader(
            conn_str=secrets_manager.get_secret(config.SECRET_STORAGE_ACCOUNT),
            container=self.CONTAINER_NAME
        )
        blob_service_client = BlobServiceClient(
            account_url=ACCOUNT_URL,
            credential=default_credential
        )
        self.container_client = blob_service_client.get_container_client(container=self.CONTAINER_NAME)

        azure_search_key = secrets_manager.get_secret(config.SECRET_COGNITIVE_SEARCH)
        self.credentials = AzureKeyCredential(azure_search_key)
        self.admin_client = SearchIndexClient(
            endpoint=self.ENDPOINT,
            credential=self.credentials
        )

    def create(self, index_name: str, department, documents: list, chunk_size: int, chunk_overlap: int, progress_bar, internet_search: bool) -> None:
        formatted_index_name = index_name.strip().lower().replace(' ', '-')
        directory = f"{department.name}/{formatted_index_name}/"
        
        try:
            progress_bar.progress(10, "Creating index...")
            self.__create_index(formatted_index_name)
            
            progress_bar.progress(25, "Uploading documents...")
            self.__upload_documents(directory, documents, internet_search)

            progress_bar.progress(50, "Splitting documents into chunks...")
            split_documents = self.__retrieve_split_documents(directory, chunk_size, chunk_overlap)
            
            progress_bar.progress(75, "Creating indexes...")
            index_documents = self.__create_index_documents(split_documents)
            
            progress_bar.progress(85, "Indexing documents...")
            self.__index_documents(formatted_index_name, index_documents)
            
            progress_bar.progress(90, "Finishing up...")
            self.index_repository.create_knowledge_base(formatted_index_name, index_name, department)
            progress_bar.progress(100, "")
        except:
            progress_bar.empty()
            self.__rollback_knowledge_base(formatted_index_name, directory)
            raise

    def __rollback_knowledge_base(self, index: str, directory: str) -> None:
        # Delete files if they were uploaded
        document_names = self.__retrieve_document_names(directory)
        self.__delete_documents(document_names)
        self.__delete_directory(directory[:-1])

        # Remove the department directory if it's empty
        department = directory.split("/")[0]
        documents_length = len(list(self.__retrieve_document_names(department)))
        if documents_length == 1:
            self.__delete_directory(department)

        # Delete the index if it was created
        self.__delete_index(index)

        # Delete KB if it was created
        knowledge_base = self.index_repository.get_knowledge_base(index)
        if knowledge_base is not None:
            self.index_repository.delete_knowledge_base(knowledge_base)
    
    def rollback(self, index_name: str, department) -> None:
        index = index_name.strip().lower().replace(' ', '-')
        directory = f"{department.name}/{index}/"
        self.__rollback_knowledge_base(index, directory)

    def delete(self, knowledge_base: DocumentKnowledgeBase) -> None:
        directory = f"{knowledge_base.department}/{knowledge_base.index}/"
        self.__rollback_knowledge_base(knowledge_base.index, directory)

    def __delete_documents(self, document_names: list) -> None:
        for document_name in document_names:
            self.container_client.delete_blob(document_name)

    def __delete_directory(self, directory: str) -> None:
        try:
            self.container_client.delete_blob(directory)
        except ResourceNotFoundError:
            pass

    def __delete_index(self, index_name: str) -> None:
        self.admin_client.delete_index(index_name)

    def __download_documents(self, directory: str, documents: list, text_content: bool) -> None:
        if text_content:
            self.__upload_text_content(directory, documents)
        else:
            self.__download_files(directory, documents)
    
    def __download_files(self, directory: str, documents: list) -> None:
        for document in documents:
            self.container_client.upload_blob(f"{directory}{document.name}", document)
    
    def __upload_text_content(self, directory: str, documents: list) -> None:
        for document in documents:
            self.container_client.upload_blob(f"{directory}{document['name']}", document["content"].encode("utf-8"))

    def __retrieve_document_names(self, directory: str) -> list:
        return self.container_client.list_blob_names(name_starts_with=directory)

    def __retrieve_split_documents(self, directory: str, chunk_size: int, chunk_overlap: int) -> list:
        self.directory_loader.prefix = directory

        text_splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        return self.directory_loader.load_and_split(text_splitter)

    def __create_index_documents(self, documents: list) -> list:
        documents_contents = [dict(document)["page_content"] for document in documents]
        embeddings = self.embeddings.embed_documents(documents_contents)

        indexes = []

        for i, document in enumerate(documents):
            indexes.append({
                "@search.action": "upload",
                "content": dict(document)["page_content"],
                "filepath": dict(document)["metadata"]["source"],
                "id": str(i),
                "contentVector": embeddings[i],
            })

        return indexes

    def __create_index(self, index_name: str) -> None:
        # Create a search index
        fields = [
            SimpleField(name="id", type=SearchFieldDataType.String, key=True, sortable=True, filterable=True, facetable=True),
            SimpleField(name="filepath", type=SearchFieldDataType.String),
            SearchableField(name="content", type=SearchFieldDataType.String),
            SearchField(name="contentVector", type=SearchFieldDataType.Collection(SearchFieldDataType.Single), searchable=True,
                        vector_search_dimensions=1536, vector_search_profile_name="my-vector-config")
        ]
        vector_search = VectorSearch(
            profiles=[
                VectorSearchProfile(
                    name="my-vector-config",
                    algorithm_configuration_name="my-algorithm-config")
                    ],
            algorithms=[
                HnswAlgorithmConfiguration(
                    name="my-algorithm-config",
                    kind="hnsw",
                    parameters={
                        "m": 4,
                        "efConstruction": 400,
                        "efSearch": 500,
                        "metric": "cosine"
                    }
                )
            ]
        )

        semantic_config = SemanticConfiguration(
            name="my-semantic-config",
            prioritized_fields=SemanticPrioritizedFields(
                content_fields=[SemanticField(field_name="content")]
            )
        )

        # Create the semantic settings with the configuration
        semantic_settings = SemanticSearch(configurations=[semantic_config])

        # Create the search index with the semantic settings
        index = SearchIndex(
            name=index_name,
            fields=fields,
            vector_search=vector_search,
            semantic_search=semantic_settings
        )

        self.admin_client.create_index(index)

    def __index_documents(self, index_name: str, documents: list) -> None:
        self.search_client = SearchClient(
            endpoint=self.ENDPOINT,
            index_name=index_name,
            credential=self.credentials,
        )
        self.search_client.upload_documents(documents=documents)
