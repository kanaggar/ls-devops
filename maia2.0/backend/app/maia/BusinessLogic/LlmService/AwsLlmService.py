from io import BytesIO
import os
import base64
import uuid
import boto3
import pandas as pd
import asyncio
from loguru import logger
from langchain_aws import ChatBedrock
from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits.sql.base import create_sql_agent
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain.agents.agent_types import AgentType
from langchain_experimental.agents.agent_toolkits import create_pandas_dataframe_agent
from langchain_community.embeddings import BedrockEmbeddings
from langchain_openai import AzureChatOpenAI
from opensearchpy import OpenSearch, RequestsHttpConnection, AWSV4SignerAuth
from queue import SimpleQueue
from BusinessLogic.Config import AwsConfig
from BusinessLogic.LlmParameters import LlmParameters
from BusinessLogic.LlmService.LlmService import LlmService
from BusinessLogic.Utils import validate_single_doc_file_format
from DataAccess.DocumentRetriever.AwsDocumentRetriever import AwsDocumentRetriever
from DataAccess.SecretsManager.SecretsManager import SecretsManager
from BusinessLogic.Utils import EXCEL_MIME_TYPE
from BusinessLogic.Constants import ConversationScope

class AwsLlmService(LlmService):
    def __init__(self, config: AwsConfig, secrets_manager: SecretsManager) -> None:
        self.config = config
        self.stream_agent = None
        self.secrets_manager = secrets_manager
        self.region = config.REGION
        self.BUCKET_NAME = config.DOCUMENT_BUCKET
        self.REGION = config.REGION
        self.index_name = config.IN_SESSION_INDEX
        self.s3_client = boto3.client(config.S3_SERVICE)
        self.bedrock_client = boto3.client(
            service_name=config.BEDROCK_SERVICE,
            endpoint_url=config.BEDROCK_ENDPOINT_URL,
            region_name=self.region,
        )
        self.__embeddings = BedrockEmbeddings(
            client=self.bedrock_client,
            model_id=config.EMBEDDINGS_MODEL,
            region_name=self.region,
        )
        host = config.SEARCH_ENDPOINT_URL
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
        self.streaming_queue = SimpleQueue()
        self.streaming_finished_token = object()
        llm = ChatBedrock(model_id=config.MODEL_ID_CLAUDE, client=self.bedrock_client)

        super().__init__(llm, self.config ,config.MODEL_ID_CLAUDE)

    async def invoke_model_non_stream(
        self,
        global_config,
        llm_parameters: LlmParameters,
        overrides: dict,
        chat_history: list[dict],
        query,
        scope,
        user_id,
        request,
    ):
        self.__initialise_llm(llm_parameters, global_config)
        if scope == ConversationScope.INTERNET_SEARCH:
            secrets = (
                self.secrets_manager.get_secret(self.config.GOOGLE_API_KEY),
                self.secrets_manager.get_secret(self.config.GOOGLE_CSE_ID),
            )
            response = await self.get_internet_answer(
                llm_parameters,
                self.__embeddings,
                self.config.EMBEDDINGS_DIMENSION,
                query,
                secrets,
                overrides.get("numSearchResults"),
                chat_history,
                scope,
            )
            await LlmService.post_processing(
                self,
                response["data"]["answer"],
                query,
                user_id,
                scope,
                overrides,
                request.group,
                llm_parameters,
                request.createdBy,
                response["data"]["token_count"]
            )
            return response
        elif scope == ConversationScope.IN_SESSION:
            file_format = self.get_file_format(overrides.get("contentType"))
            validate_single_doc_file_format(file_format)
            response = await self.get_xlsx_file_answer(overrides.get("KB_IDX"), query)
            await LlmService.post_processing(
                self,
                response,
                query,
                user_id,
                scope,
                overrides,
                request.group,
                llm_parameters,
                request.createdBy,
            )
            return {"data": response}

        elif scope == ConversationScope.IMAGE_GENERATION:
            # Passing the bedrock client as we need to call the invoke_model method to generate the image
            response = await self.get_image_answer(llm_parameters, query)
            await LlmService.post_processing(
                self,
                response["answer"],
                query,
                user_id,
                scope,
                overrides,
                request.group,
                llm_parameters,
                request.createdBy
            )
            return {"data": response}

        else:
            response = await self.__get_database_answer(
                global_config, query, overrides.get("KB_IDX")
            )
            await LlmService.post_processing(
                self,
                response,
                query,
                user_id,
                scope,
                overrides,
                request.group,
                llm_parameters,
                request.createdBy
            )
            return {"data": response}

    async def invoke_model(
        self,
        global_config,
        llm_parameters: LlmParameters,
        overrides: dict,
        chat_history: list[dict],
        query,
        scope,
        user_id,
        request,
    ):
        self.__initialise_llm(llm_parameters, global_config)

        if scope == ConversationScope.IN_SESSION:
            file_format = self.get_file_format(overrides.get("contentType"))
            validate_single_doc_file_format(file_format)
            document_retriever = AwsDocumentRetriever(
                self.__embeddings,
                self.region,
                self.config.IN_SESSION_INDEX,
                self.config,
            )
            async for token in self.get_document_answer(
                document_retriever,
                request.group,
                overrides,
                scope,
                llm_parameters,
                chat_history,
                query,
                request.sessionId,
                request.createdBy,
                user_id,
                True,
            ):
                yield token

        elif scope == ConversationScope.IN_SESSION_IMAGE:
            async for token in LlmService.get_image_analysis_answer(
                self,
                llm_parameters,
                overrides.get("imageBase64"),
                query,
                user_id,
                scope,
                request.group,
                request.createdBy,
            ):
                yield token

        elif scope == ConversationScope.KNOWLEDGE_BASE:
            document_retriever = AwsDocumentRetriever(
                self.__embeddings, self.region, overrides.get("KB_IDX"), self.config
            )
            async for token in self.get_document_answer(
                document_retriever,
                request.group,
                overrides,
                scope,
                llm_parameters,
                chat_history,
                query,
                request.sessionId,
                request.createdBy,
                user_id,
                in_session=False,
            ):
                yield token

        else:
            async for token in self.get_regular_answer(
                llm_parameters,
                chat_history,
                query,
                user_id,
                scope,
                overrides,
                request.group,
                request.createdBy,
                global_config,
            ):
                yield token

    def __initialise_llm(self, llm_parameters: LlmParameters, global_config) -> None:
        logger.info('Initializing LLM')
        self.llm = llm_parameters.llm_initializer()

    async def __get_database_answer(self, global_config, prompt, kb_idx) -> str:
        # Stop sequence key name for Llama is not supported with AWS Bedrock: https://github.com/langchain-ai/langchain/issues/20053
        # TODO: Replace the asyncio event loop usage with async boto3 for better performance and non-blocking I/O operations.
        loop = asyncio.get_event_loop()
        filtered_knowledge_bases = await loop.run_in_executor(
            None,
            global_config.factory.create_knowledge_base_repository().get_sql_details,
            kb_idx,
        )
        conn = filtered_knowledge_bases[0].connection_string_secret_id
        few_shots = filtered_knowledge_bases[0].few_shots
        db_connection_string = self.secrets_manager.get_secret(conn)
        db = SQLDatabase.from_uri(db_connection_string)
        retriever_tool = await self.get_sql_retriever_tool(few_shots, self.__embeddings)
        logger.info('Creating SQL Agent')
        agent_executor = create_sql_agent(
            llm=self.llm,
            toolkit=SQLDatabaseToolkit(db=db, llm=self.llm),
            verbose=self.config.VERBOSE_MODE,
            agent_type=AgentType.ZERO_SHOT_REACT_DESCRIPTION,
            extra_tools=[retriever_tool],
        )
        agent_executor.handle_parsing_errors = True
        logger.info('Executing SQL Agent')
        response = await agent_executor.ainvoke({"input": prompt})

        return {"answer": response["output"]}

    def get_file_format(self, file_extension):
        valid_formats = ["xlsx", "pdf", "docx", "pptx", "txt"]
        file_types = {
            "application/pdf": "pdf",
            "text/plain": "txt",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation": "pptx",
        }
        if file_extension in file_types:
            file_type = file_types[file_extension]
            return file_type
        
        logger.error(f"Invalid document file format, please use one of: {', '.join(valid_formats)}")
        raise Exception(
            f"Invalid document file format, please use one of: {', '.join(valid_formats)}"
        )

    def retrieve_io_file_content(self, directory: str) -> list:
        document_names = self.s3_client.list_objects_v2(
            Bucket=self.BUCKET_NAME, Prefix=directory
        )

        if document_names["KeyCount"] == 0:
            return []

        files = [document_name["Key"] for document_name in document_names["Contents"]]
        response = self.s3_client.get_object(
            Bucket=self.config.DOCUMENT_BUCKET, Key=files[0]
        )

        # Read the file content to a BytesIO object
        file_content = response["Body"].read()
        excel_data = BytesIO(file_content)
        df_dict = pd.read_excel(excel_data, sheet_name=None)

        return df_dict

    async def get_xlsx_file_answer(self, file_path, prompt) -> str:
        # Stop sequence key name for Llama is not supported with AWS Bedrock: https://github.com/langchain-ai/langchain/issues/20053
        """
        Passes a single document through the RAG pipeline.
        Uses pandas_dataframe_agent for excel files.
        """

        # TODO: Replace the asyncio event loop usage with async boto3 for better performance and non-blocking I/O operations.
        loop = asyncio.get_event_loop()
        df_dict = await loop.run_in_executor(
            None, self.retrieve_io_file_content, file_path
        )
        # Handle excel files (agent-based)
        response = await self.get_pandas_dataframe_agent_response(df_dict, prompt)
        return response

    async def get_pandas_dataframe_agent_response(self, df_dict, prompt):
        """
        Creates and runs the pandas dataframe agent and returns its response.
        This is for working with large excel files with multiple sheets.
        """
        df_list = [df for df in df_dict.values()]
        logger.info('Creating Pandas Dataframe Agent')
        unique_id = uuid.uuid4()
        image_file_path = f"images/chart_{unique_id}.png"

        if isinstance(self.llm, AzureChatOpenAI):
            self.llm.max_tokens = None
            agent_executor = create_pandas_dataframe_agent(
                self.llm,
                df_list,
                verbose=self.config.VERBOSE_MODE,
                agent_type = AgentType.OPENAI_FUNCTIONS,
                agent_executor_kwargs={"handle_parsing_errors":True},
                allow_dangerous_code=True,
            )
        else:
            agent_executor = create_pandas_dataframe_agent(
                        self.llm,
                        df_list,
                        verbose=self.config.VERBOSE_MODE,
                        allow_dangerous_code=True,
                        agent_executor_kwargs={"handle_parsing_errors":True},
                    )
        prompt_instructions_for_charts = self.config.SYSTEM_PROMPTS["CHART_GEN_PROMPT"].format(image_file_path=image_file_path)
        agent_executor.handle_parsing_errors = True
        logger.info('Executing Pandas Dataframe Agent')
        response = await agent_executor.ainvoke({"input": prompt_instructions_for_charts + prompt})
        answer = {"answer": response["output"]}
        
        # Check if a chart was generated, convert to base64, and delete.
        if os.path.exists(image_file_path):
            with open(image_file_path, "rb") as image_file:
                image_base64 = base64.b64encode(image_file.read()).decode('utf-8')
            
            os.remove(image_file_path)

            answer["image_base64"] = image_base64
        
        return answer