import boto3
from loguru import logger
from opensearchpy import RequestsHttpConnection, AWSV4SignerAuth
from langchain_community.vectorstores import OpenSearchVectorSearch
from BusinessLogic.Config import AwsConfig


class AwsDocumentRetriever:
    def __init__(self, embeddings, region, index, config: AwsConfig) -> None: 
        host = config.SEARCH_ENDPOINT_URL
        service = config.SEARCH_SERVICE
        credentials = boto3.Session().get_credentials()
        awsauth = AWSV4SignerAuth(credentials, region, service)

        self.embeddings = embeddings

        self.vector_search = OpenSearchVectorSearch(
            opensearch_url=f"https://{host}",
            index_name=index,
            embedding_function=embeddings,
            http_auth=awsauth,
            use_ssl=True,
            verify_certs=True,
            connection_class=RequestsHttpConnection,
        )

    async def get_vector_store_retriever(
        self, query, topK, score_threshold, session_id, user_id, in_session
    ):
        # topK needs to be greater than zero for the retriever
        if topK <= 0:
            topK = 1
        if in_session:
            logger.info('Search initiated for in-session')
            filter_dict = {
                "bool": {
                    "must": [
                        {"match": {"metadata.user_id.keyword": user_id}},
                        {"match": {"metadata.session_id.keyword": session_id}},
                    ]
                }
            }
            logger.info('Performing similarity search with score')
            docs_with_score = await self.vector_search.asimilarity_search_with_score(
                query,
                topK,
                search_type="approximate_search",
                boolean_filter=filter_dict,
            )
        else:
            logger.info('Search initiated for knowledge-base')
            logger.info('Performing similarity search with score')
            docs_with_score = await self.vector_search.asimilarity_search_with_score(
                query, topK
            )

        filtered_docs = self.filter_docs_by_score_threshold(
            docs_with_score, score_threshold
        )

        # Prepending source documents with ref-ids to achieve inline-citation
        logger.info('Prepending all filtered source documents with unique sequential reference IDs')
        counter = 1
        if filtered_docs:
            for doc in filtered_docs:
                doc.page_content = (
                    "Reference [" + str(counter) + "] : " + doc.page_content
                )
                counter += 1

        return filtered_docs

    def filter_docs_by_score_threshold(self, docs, score_threshold):
        logger.info(f'Filtering retrieved documents based on score threshold: {score_threshold}')
        filtered_documents = []

        for doc in docs:
            document_object = doc[0]
            score = doc[1]

            if score >= score_threshold:
                filtered_documents.append(document_object)
            else:
                # The documents after this one are not going to have score > score_threshold either,
                # (because they are sorted by score in descending order),
                # so we break out of the for loop.
                break

        return filtered_documents
