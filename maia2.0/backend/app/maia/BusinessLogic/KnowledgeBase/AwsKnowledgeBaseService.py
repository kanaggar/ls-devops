import json
import os
import time
import shutil
import boto3
from datetime import datetime
from loguru import logger
from botocore.exceptions import ClientError
from langchain_community.document_loaders import S3DirectoryLoader
from langchain_community.embeddings import BedrockEmbeddings
from langchain_community.document_loaders import UnstructuredFileLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from opensearchpy import OpenSearch, RequestsHttpConnection, AWSV4SignerAuth

from BusinessLogic.Config import AwsConfig
from BusinessLogic.KnowledgeBase.KnowledgeBaseService import KnowledgeBaseService
from DataAccess.KnowledgeBase.AwsKnowledgeBaseRepository import (
    AwsKnowledgeBaseRepository,
)
from utils.index_name_formatter import index_formatter
from DataAccess.KnowledgeBase.KnowledgeBase import DocumentKnowledgeBase
from BusinessLogic.Helpers.InternetSearchHelpers import InternetSearchHelpers
from BusinessLogic.Constants import S3Paths


class AwsKnowledgeBaseService(KnowledgeBaseService):
    def __init__(
        self, knowledge_base_repository: AwsKnowledgeBaseRepository, config: AwsConfig
    ) -> None:
        super().__init__(knowledge_base_repository)

        self.BUCKET_NAME = config.DOCUMENT_BUCKET
        self.config = config
        self.index_name = config.IN_SESSION_INDEX
        self.REGION = config.REGION
        self.s3_client = boto3.client(config.S3_SERVICE)
        self.directory_loader = S3DirectoryLoader(
            bucket=self.BUCKET_NAME, region_name=self.REGION
        )
        bedrock = boto3.client(
            service_name=config.BEDROCK_SERVICE,
            endpoint_url=config.BEDROCK_ENDPOINT_URL,
            region_name=self.REGION,
        )
        self.textract = boto3.client(service_name="textract", region_name=self.REGION)
        self.embeddings = BedrockEmbeddings(
            client=bedrock, model_id=config.EMBEDDINGS_MODEL, region_name=self.REGION
        )
        host = config.SEARCH_ENDPOINT_URL
        self.local_file_path = None
        service = config.SEARCH_SERVICE
        credentials = boto3.Session().get_credentials()
        aws_auth = AWSV4SignerAuth(credentials, self.REGION, service)
        self.open_search = OpenSearch(
            hosts=[{"host": host, "port": 443}],
            http_auth=aws_auth,
            use_ssl=True,
            verify_certs=True,
            connection_class=RequestsHttpConnection,
        )

    def create(self, request, global_config) -> None:
        formatted_index_name = index_formatter(request.knowledgeBaseName)
        try:
            self.__create_index(formatted_index_name)
            logger.info(f'Created OpenSearch Index: {formatted_index_name}')

            if request.ocr:
                logger.info('OCR process initiated')
                document_names = self.__retrieve_document_names(request.references)
                scanned_documents = self.__get_text_from_scanned_documents(
                    document_names
                )
                logger.info(
                    "OCR process complete. Deleting original files and retaining text extracted from it."
                )
                self.__delete_documents(document_names)
                self.__upload_text_content(request.references, scanned_documents)
            elif request.category == "internet-search":
                self.__download_documents(request)
            else:
                pass

            split_documents = self.__retrieve_split_documents(
                request, request.chunkSize, request.chunkOverlap
            )
            index_documents = self.__bulk_api_create_index_documents(split_documents)
            self.__bulk_api_index_documents(formatted_index_name, index_documents)
            self.index_repository.create_knowledge_base(
                formatted_index_name,
                request.knowledgeBaseName,
                request.group,
                request.default,
            )
            is_all_docs_searchable = self.check_searchable_docs(
                formatted_index_name,
                request.userId,
                request.sessionId,
                len(split_documents),
            )
            if is_all_docs_searchable:
                logger.info(f"New Knowledge-Base {formatted_index_name} is added.")
                global_config.factory.create_file_uploads_repository().update_session_status(
                    request.sessionId, "success"
                )
            else:
                global_config.factory.create_file_uploads_repository().update_session_status(
                    request.sessionId, "error"
                )

        except:
            global_config.factory.create_file_uploads_repository().update_session_status(
                request.sessionId, "error"
            )
            logger.info("Knowledge-Base Creation Failed.")
            logger.info("Rollback Initiated.")
            self.__rollback_knowledge_base(
                formatted_index_name, request.knowledgeBaseName, request.references
            )
            raise

    def process_single_doc(
        self, session_id, user_id, group, dir_path, global_config
    ):
        """
        This function is called in case of in-session file uploads. It includes downloading the user uploaded file from S3, splitting
        it into chunks, creating its vectors and finally indexing them into opensearch.
        """
        try:
            s3_file_paths = self.retrieve_document_names(dir_path)
            if s3_file_paths is None:
                global_config.factory.create_file_uploads_repository().update_session_status(
                    session_id, "error"
                )
            else:
                local_file_path = f"{user_id}/{group}/{s3_file_paths[0]}"
                download_doc = self.download_and_store_single_doc(
                    s3_file_paths[0], local_file_path
                )
                if not download_doc:
                    global_config.factory.create_file_uploads_repository().update_session_status(
                        session_id, "error"
                    )
                else:
                    is_indexed, num_of_chunks = self.index_single_doc(
                        user_id, session_id, local_file_path
                    )
                    if is_indexed:
                        is_all_docs_searchable = self.check_searchable_docs(
                            self.config.IN_SESSION_INDEX,
                            user_id,
                            session_id,
                            num_of_chunks,
                            True,
                        )
                        if is_all_docs_searchable:
                            global_config.factory.create_file_uploads_repository().update_session_status(
                                session_id, "success"
                            )
                        else:
                            global_config.factory.create_file_uploads_repository().update_session_status(
                                session_id, "error"
                            )
                    else:
                        global_config.factory.create_file_uploads_repository().update_session_status(
                            session_id, "error"
                        )
        except Exception as e:
            if os.path.exists(user_id):
                shutil.rmtree(user_id)
            global_config.factory.create_file_uploads_repository().update_session_status(
                session_id, "error"
            )
            raise

    def index_single_doc(self, user_id, session_id, local_file_path):
        if os.path.exists(local_file_path):
            if not self.open_search.indices.exists(index=self.index_name):
                logger.info("Index does not exist, Hence, creating new Index.")
                self.__create_index(self.index_name)
                logger.info("Index created successfully.")

            loader = UnstructuredFileLoader(
                local_file_path, mode="single", strategy="fast"
            )
            docs = loader.load_and_split()
            chunks = []
            for doc in docs:
                chunks.append(doc.page_content)
            no_of_chunks = len(chunks)
            logger.info(f'Uploaded document has been split into {no_of_chunks} chunks')
            embeddings = self.embeddings.embed_documents(chunks)

            try:
                logger.info("Appending records to the Index.")
                for chunk, embedding in zip(chunks, embeddings):
                    self.open_search.index(
                        index=self.index_name,
                        body={
                            "vector_field": embedding,
                            "text": chunk,
                            "metadata": {"user_id": user_id, "session_id": session_id, "timestamp": datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')}, # The timestamp is included to facilitate the configuration of a TTL in the future.
                        },
                    )
                logger.info("Indexing documents for In-Session successful.")
                return True, len(chunks)

            except ClientError as e:
                error_code = e.response["Error"]["Code"]
                error_message = e.response["Error"]["Message"]
                logger.error(f"ClientError: {error_code} - {error_message}")
                if os.path.exists(user_id):
                    shutil.rmtree(user_id)
                return False, None
        else:
            return False, None

    def download_and_store_single_doc(self, file_path, local_file_path):
        parts = local_file_path.split("/")
        check_path = "/".join(parts[0:1])
        if os.path.exists(check_path):
            logger.info("The path with same User-ID already exists.")
            shutil.rmtree(check_path)
        dir_path = os.path.dirname(local_file_path)
        os.makedirs(dir_path)
        logger.info("Downloading the file from S3.")
        try:
            self.s3_client.download_file(self.BUCKET_NAME, file_path, local_file_path)
            logger.info("Download from S3 complete.")
            if os.path.exists(local_file_path):
                return True
            else:
                return False
        except Exception as e:
            if os.path.exists(check_path):
                shutil.rmtree(check_path)
            return False

    def retrieve_document_names(self, directory_path: str) -> list:
        document_names = self.s3_client.list_objects_v2(
            Bucket=self.BUCKET_NAME, Prefix=directory_path
        )
        if document_names["KeyCount"] == 0:
            return []

        return [document_name["Key"] for document_name in document_names["Contents"]]

    def check_searchable_docs(
        self, index_name, user_id, session_id, num_of_chunks, in_session: bool = False
    ):
        expected_document_count = num_of_chunks
        max_retries = 60
        retry_timeout = 3  # 3 seconds
        query_in_session = {
            "query": {
                "bool": {
                    "must": [
                        {"match": {"metadata.user_id.keyword": user_id}},
                        {"match": {"metadata.session_id.keyword": session_id}},
                    ]
                }
            }
        }

        for attempt in range(max_retries):
            try:
                if in_session:
                    response = self.open_search.count(
                        index=index_name, body=query_in_session
                    )
                else:
                    response = self.open_search.count(index=index_name)

                document_count = response["count"]

                if document_count == expected_document_count:
                    return True

                if document_count:
                    logger.info(
                        f"[POLLING] Attempt {attempt + 1}: Only {document_count} documents are searchable. Retrying in {retry_timeout} seconds..."
                    )
                    time.sleep(retry_timeout)
                else:
                    logger.info(
                        f"[POLLING] Attempt {attempt + 1}: Zero searchable documents found. Retrying in {retry_timeout} seconds..."
                    )
                    time.sleep(retry_timeout)
            except:
                logger.info(f"[POLLING] Attempt {attempt + 1}: Retrying in {retry_timeout} seconds...")
                time.sleep(retry_timeout)

        logger.info(
            f"[POLLING] Failed to find all {expected_document_count} documents after {max_retries} retries."
        )
        return False

    def __rollback_knowledge_base(
        self, index: str, index_name: str, directory: str
    ) -> None:
        # Delete the index if it was created
        if self.open_search.indices.exists(index):
            self.__delete_index(index)

        # Delete files if they were uploaded
        document_names = self.__retrieve_document_names(directory)
        if document_names:
            self.__delete_documents(document_names)

        # Delete KB if it was created
        self.index_repository.delete_knowledge_base(index_name)

    def rollback(self, index_name, user_id, session_id, group, category) -> None:
        try:
            if category == "in-session":
                if self.open_search.indices.exists(index=category):
                    self.__delete_docs_in_session(user_id, session_id)
                return True
            else:
                index = index_name.strip().lower().replace(" ", "-")
                directory = S3Paths.CHAT_KB + f"{group}/{index}/"
                self.__rollback_knowledge_base(index, index_name, directory)
                return True
        except Exception as e:
            logger.error(f'Exception occurred during rollback: {e}')
            return False

    def delete(self, knowledge_base: DocumentKnowledgeBase) -> None:
        directory = S3Paths.CHAT_KB + f"{knowledge_base.group}/{knowledge_base.index}/"
        self.__rollback_knowledge_base(
            knowledge_base.index, knowledge_base.index_name, directory
        )

    def __delete_documents(self, document_names: list) -> None:
        objects_to_delete = [{"Key": document} for document in document_names]

        self.s3_client.delete_objects(
            Bucket=self.BUCKET_NAME, Delete={"Objects": objects_to_delete}
        )
        logger.info('Document(s) from S3 deleted successfully')

    def __delete_docs_in_session(self, user_id, session_id) -> None:
        count_query = {
            "query": {
                "bool": {
                    "must": [
                        {"match": {"metadata.user_id.keyword": user_id}},
                        {"match": {"metadata.session_id.keyword": session_id}},
                    ]
                }
            }
        }
        doc_count = self.open_search.count(index=self.config.IN_SESSION_INDEX, body=count_query)
        size = doc_count.get("count")
        
        search_query = {
            "query": {
                "bool": {
                    "must": [
                        {"match": {"metadata.user_id.keyword": user_id}},
                        {"match": {"metadata.session_id.keyword": session_id}},
                    ]
                }
            },
            "size": size
        }
        logger.info(f"Searching for docs with user_id={user_id}")
        search_results = self.open_search.search(
            index=self.config.IN_SESSION_INDEX, body=search_query
        )  
        
        if search_results:
            ids = [hit["_id"] for hit in search_results["hits"]["hits"]]
            for doc_id in ids:
                self.open_search.delete(index=self.config.IN_SESSION_INDEX, id=doc_id)
                
        logger.info(f'{size} documents under {user_id} in OpenSearch is deleted successfully')

    def __delete_index(self, index_name: str) -> None:
        self.open_search.indices.delete(index_name)
        logger.info(f'Index {index_name} is deleted successfully')

    def __download_documents(self, request) -> None:
        scraped_content = InternetSearchHelpers().scrape_content_from_urls(
            request.references
        )
        formatted_index_name = index_formatter(request.knowledgeBaseName)
        directory = S3Paths.CHAT_KB + f"{request.group}/{formatted_index_name}"
        self.__upload_text_content(directory, scraped_content)

    def __upload_text_content(self, directory: str, documents: list) -> None:
        for document in documents:
            self.s3_client.put_object(
                Body=document["content"].encode("utf-8"),
                Bucket=self.BUCKET_NAME,
                Key=f"{directory}/{document['name']}",
            )

    def __retrieve_document_names(self, directory: str) -> list:
        logger.info("Retrieving all document names from S3")
        document_names = self.s3_client.list_objects_v2(
            Bucket=self.BUCKET_NAME, Prefix=directory
        )

        if document_names["KeyCount"] == 0:
            return []

        return [document_name["Key"] for document_name in document_names["Contents"]]

    def __retrieve_split_documents(
        self, request: str, chunk_size: int, chunk_overlap: int
    ) -> list:
        formatted_index_name = index_formatter(request.knowledgeBaseName)
        directory = S3Paths.CHAT_KB + f"{request.group}/{formatted_index_name}"
        self.directory_loader.prefix = directory
        text_splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
            chunk_size=chunk_size, chunk_overlap=chunk_overlap
        )

        return self.directory_loader.load_and_split(text_splitter)

    def __create_index(self, index_name: str) -> None:
        index_body = {
            "mappings": {
                "properties": {
                    "vector_field": {
                        "type": "knn_vector",
                        "dimension": self.config.EMBEDDINGS_DIMENSION,
                        "method": {
                            "name": "hnsw",
                            "space_type": "cosinesimil",
                            "engine": "nmslib",
                            "parameters": {"ef_construction": 512, "m": 16},
                        },
                    },
                    "text": {"type": "text"},
                    "metadata": {"type": "object"},
                }
            },
            "settings": {"index": {"knn": True, "knn.algo_param.ef_search": 512}},
        }

        self.open_search.indices.create(index_name, body=index_body)
        time.sleep(10)

    def __bulk_api_create_index_documents(self, documents: list) -> list:
        documents_contents = [document.page_content for document in documents]
        embeddings = self.embeddings.embed_documents(documents_contents)

        indexes = []
        for i, document in enumerate(documents):
            indexes.append(
                {
                    "vector_field": embeddings[i],
                    "text": document.page_content,
                    "metadata": {"source": document.metadata["source"]},
                }
            )

        return indexes

    def __bulk_api_payload_constructor(self, documents: list, action: dict) -> str:
        """
        Construct payload for the bulk API

        Working payload examples:
        - '{"index": {"_index": "ark-test-delete-me3"}}\n{"title": "Moneyball", "director": "Bennett Miller", "year": "2011"}\n{"index": {"_index": "ark-test-delete-me3"}}\n{"title": "Apollo 13", "director": "Richie Cunningham", "year": "1994"}\n'
        - '{"index": {"_index": "ark-test-delete-me8"}}\n{"vector_field": [0.123,-0.123,0.234], "text": "page content", "metadata": {"source": "s3://lfs-ai-app-docs/Finance/<KB>/langchain-data-security-policy.pdf"}}\n'

        Useful resources:
        - https://opensearch.org/docs/latest/clients/python-low-level/#performing-bulk-operations
        - https://stackoverflow.com/questions/72544983/how-can-i-bulk-upload-json-records-to-aws-opensearch-index-using-a-python-client
        """
        action_string = f"{json.dumps(action)}\n"
        payload_string = ""

        for doc in documents:
            document_string = f"{json.dumps(doc)}\n"
            payload_string += f"{action_string}{document_string}"

        return payload_string

    def __bulk_api_index_documents(self, index_name: str, documents: list) -> None:
        """
        Example response:
        {'took': 709, 'errors': False, 'items': [{'index': {'_index': 'ark-test-delete-me9', '_id': '1%3A0%3AUTnSjIwBt5ISXraS7hlQ', '_version': 1, 'result': 'created', '_shards': {'total': 0, 'successful': 0, 'failed': 0}, '_seq_no': 0, '_primary_term': 0, 'status': 201}}, {'index': {'_index': 'ark-test-delete-me9', '_id': '1%3A0%3AUjnSjIwBt5ISXraS7hlQ', '_version': 1, 'result': 'created', '_shards': {'total': 0, 'successful': 0, 'failed': 0}, '_seq_no': 0, '_primary_term': 0, 'status': 201}}, {'index': {'_index': 'ark-test-delete-me9', '_id': '1%3A0%3AUznSjIwBt5ISXraS7hlQ', '_version': 1, 'result': 'created', '_shards': {'total': 0, 'successful': 0, 'failed': 0}, '_seq_no': 0, '_primary_term': 0, 'status': 201}}, {'index': {'_index': 'ark-test-delete-me9', '_id': '1%3A0%3AVDnSjIwBt5ISXraS7hlQ', '_version': 1, 'result': 'created', '_shards': {'total': 0, 'successful': 0, 'failed': 0}, '_seq_no': 0, '_primary_term': 0, 'status': 201}}, {'index': {'_index': 'ark-test-delete-me9', '_id': '1%3A0%3AVTnSjIwBt5ISXraS7hlQ', '_version': 1, 'result': 'created', '_shards': {'total': 0, 'successful': 0, 'failed': 0}, '_seq_no': 0, '_primary_term': 0, 'status': 201}}, {'index': {'_index': 'ark-test-delete-me9', '_id': '1%3A0%3AVjnSjIwBt5ISXraS7hlQ', '_version': 1, 'result': 'created', '_shards': {'total': 0, 'successful': 0, 'failed': 0}, '_seq_no': 0, '_primary_term': 0, 'status': 201}}, {'index': {'_index': 'ark-test-delete-me9', '_id': '1%3A0%3AVznSjIwBt5ISXraS7hlQ', '_version': 1, 'result': 'created', '_shards': {'total': 0, 'successful': 0, 'failed': 0}, '_seq_no': 0, '_primary_term': 0, 'status': 201}}, {'index': {'_index': 'ark-test-delete-me9', '_id': '1%3A0%3AWDnSjIwBt5ISXraS7hlQ', '_version': 1, 'result': 'created', '_shards': {'total': 0, 'successful': 0, 'failed': 0}, '_seq_no': 0, '_primary_term': 0, 'status': 201}}, {'index': {'_index': 'ark-test-delete-me9', '_id': '1%3A0%3AWTnSjIwBt5ISXraS7hlQ', '_version': 1, 'result': 'created', '_shards': {'total': 0, 'successful': 0, 'failed': 0}, '_seq_no': 0, '_primary_term': 0, 'status': 201}}, {'index': {'_index': 'ark-test-delete-me9', '_id': '1%3A0%3AWjnSjIwBt5ISXraS7hlQ', '_version': 1, 'result': 'created', '_shards': {'total': 0, 'successful': 0, 'failed': 0}, '_seq_no': 0, '_primary_term': 0, 'status': 201}}]}
        """
        action = {"index": {"_index": index_name}}
        payload = self.__bulk_api_payload_constructor(documents, action)
        logger.info(f'Indexing document(s) to {index_name}')
        self.open_search.bulk(body=payload, index=index_name, timeout=60 * 5)
        logger.info(f'Indexing complete')

    def __get_text_from_scanned_documents(self, document_paths: list[str]) -> list:
        scanned_documents = []
        for filepaths in document_paths:
            scanned_document = self.__call_ocr_service(filepaths)
            scanned_documents.append(scanned_document)

        return scanned_documents

    def __call_ocr_service(self, filepath: str) -> dict:
        response = self.textract.start_document_text_detection(
            DocumentLocation={
                "S3Object": {"Bucket": self.BUCKET_NAME, "Name": filepath}
            }
        )

        job_id = response["JobId"]
        response = self.__poll_textract_job_status(job_id)
        pages = self.__read_textract_pages(job_id, response)
        document = self.__convert_textract_pages_to_document(
            os.path.basename(filepath), pages
        )

        return document

    def __poll_textract_job_status(self, job_id) -> dict:
        response = self.textract.get_document_text_detection(JobId=job_id)

        # JobStatus can be IN_PROGRESS, SUCCEEDED, FAILED, PARTIAL_SUCCESS
        while response["JobStatus"] == "IN_PROGRESS":
            time.sleep(5)
            response = self.textract.get_document_text_detection(JobId=job_id)

        return response

    def __read_textract_pages(self, job_id, response) -> list:
        # Read all the pages returned by the job
        pages = []
        pages.append(response)
        next_token = response.get("NextToken")

        while next_token:
            response = self.textract.get_document_text_detection(
                JobId=job_id, NextToken=next_token
            )
            pages.append(response)
            next_token = response.get("NextToken")

        return pages

    def __convert_textract_pages_to_document(self, filename, pages) -> dict:
        content = ""

        # Concatenate all the pages into a single string
        for page in pages:
            for item in page["Blocks"]:
                if item["BlockType"] == "LINE":
                    content += item["Text"] + "\n"

        return {"name": f"{filename}.txt", "content": content}
