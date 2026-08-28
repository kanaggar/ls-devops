import pandas as pd

from queue import SimpleQueue
from azure.identity import DefaultAzureCredential
from kink import inject
from langchain_openai import AzureChatOpenAI
from langchain.utilities.sql_database import SQLDatabase
from langchain.agents import create_sql_agent
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain.agents.agent_types import AgentType
from langchain_openai import AzureOpenAIEmbeddings
from langchain_experimental.agents.agent_toolkits import create_pandas_dataframe_agent

from BusinessLogic.Config import AzureConfig
from BusinessLogic.LlmParameters import LlmParameters
from BusinessLogic.LlmService.LlmService import LlmService
from BusinessLogic.LlmService.StreamingCallbackHandler import StreamingCallbackHandler
from BusinessLogic.Utils import validate_single_doc_file_format, parse_chart_format_from_response
from DataAccess.DocumentRetriever.AzureDocumentRetriever import AzureDocumentRetriever
from DataAccess.KnowledgeBase.KnowledgeBase import KnowledgeBase, SqlKnowledgeBase, DocumentKnowledgeBase
from DataAccess.SecretsManager.AzureSecretsManager import SecretsManager


@inject
class AzureLlmService(LlmService):
    def __init__(
        self,
        config: AzureConfig,
        secrets_manager: SecretsManager
    ) -> None:
        self.config = config
        self.secrets_manager = secrets_manager
        default_credential = DefaultAzureCredential()
        self.token = default_credential.get_token(config.CREDENTIAL_ENDPOINT_URL)
        self.__embeddings = AzureOpenAIEmbeddings(
            azure_endpoint=config.OPENAI_API_BASE,
            openai_api_version=config.OPENAI_API_VERSION,
            openai_api_key=self.token.token,
            openai_api_type=config.OPENAI_API_TYPE,
            model=config.EMBEDDINGS_MODEL,
            deployment=config.EMBEDDINGS_DEPLOYMENT,
        )
        self.streaming_queue = SimpleQueue()
        self.streaming_finished_token = object()
        llm = AzureChatOpenAI(
            azure_endpoint=config.OPENAI_API_BASE,
            openai_api_version=config.OPENAI_API_VERSION,
            openai_api_key=self.token.token,
            openai_api_type=config.OPENAI_API_TYPE,
            deployment_name=config.MODEL_ID_GPT35,
            streaming=True,
            callbacks=[StreamingCallbackHandler(self.streaming_queue, self.streaming_finished_token)]
        )

        super().__init__(llm, config.VERBOSE_MODE)

    def invoke_model(self, llm_parameters: LlmParameters, knowledge_base: KnowledgeBase, prompt: str, internet_search: bool, streaming: bool, single_doc) -> dict:
        self.__initialise_llm(llm_parameters)

        response: str = ""

        if single_doc:
            return self.get_single_doc_answer(llm_parameters, single_doc, prompt)
        elif internet_search:
            secrets = (self.secrets_manager.get_secret(self.config.GOOGLE_API_KEY), self.secrets_manager.get_secret(self.config.GOOGLE_CSE_ID))
            return self.get_internet_answer(llm_parameters, self.__embeddings, prompt, secrets)
        elif knowledge_base is None:
            response = self.get_regular_answer(prompt)
        elif isinstance(knowledge_base, DocumentKnowledgeBase):
            azure_search_key = self.secrets_manager.get_secret(self.config.SECRET_COGNITIVE_SEARCH)
            document_retriever = AzureDocumentRetriever(self.__embeddings, azure_search_key, knowledge_base.index)
            return self.get_document_answer(document_retriever, llm_parameters, prompt)
        elif isinstance(knowledge_base, SqlKnowledgeBase):
            response = self.__get_database_answer(knowledge_base, prompt)

        return {"answer": response}

    def __initialise_llm(self, llm_parameters: LlmParameters) -> None:
        self.llm = AzureChatOpenAI(
            azure_endpoint=self.config.OPENAI_API_BASE,
            openai_api_version=self.config.OPENAI_API_VERSION,
            openai_api_key=self.token.token,
            openai_api_type=self.config.OPENAI_API_TYPE,
            deployment_name=llm_parameters.modelId,
            max_tokens=llm_parameters.maxLength,
            temperature=llm_parameters.temperature,
            model_kwargs=llm_parameters.build_config(),
            streaming=True,
            callbacks=[StreamingCallbackHandler(self.streaming_queue, self.streaming_finished_token)]
        )

    def __get_database_answer(self, knowledge_base, prompt):
        db_connection_string = self.secrets_manager.get_secret(knowledge_base.connection_string_secret_id)
        db = SQLDatabase.from_uri(db_connection_string)

        retriever_tool = self.get_sql_retriever_tool(knowledge_base, self.__embeddings)

        agent_executor = create_sql_agent(
            llm=self.llm,
            toolkit=SQLDatabaseToolkit(db=db, llm=self.llm),
            verbose=self.config.VERBOSE_MODE,
            agent_type=AgentType.OPENAI_FUNCTIONS,
            extra_tools=[retriever_tool]
        )

        agent_executor.handle_parsing_errors = True

        return agent_executor.invoke({'input': prompt})['output']
    
    def get_single_doc_answer(self, llm_parameters, single_doc, prompt) -> str:
        """
        Passes a single document through the RAG pipeline.
        Uses pandas_dataframe_agent for excel files.
        """
        # Validate file format
        file_format = single_doc.name.split('.')[-1]
        validate_single_doc_file_format(file_format)

        # Handle excel files (agent-based)
        if file_format == 'xlsx':
            response = self.get_pandas_dataframe_agent_response(single_doc, prompt)
            
            # Check if there is a chart in the response
            chart, cleaned_response = parse_chart_format_from_response(response)
            response = {"answer": cleaned_response}
            
            if chart:
                response["chart"] = chart
            
            return response
        
        # Handle text files (chain-based)
        return 

    def get_pandas_dataframe_agent_response(self, single_doc, prompt):
        """
        Creates and runs the pandas dataframe agent and returns its response.
        This is for working with large excel files with multiple sheets.
        """
        df_dict = pd.read_excel(single_doc, sheet_name=None)
        df_list = [df for df in df_dict.values()]
        agent_executor = create_pandas_dataframe_agent(
            self.llm,
            df_list,
            verbose=self.config.VERBOSE_MODE,
            agent_type=AgentType.OPENAI_FUNCTIONS,
        )
        agent_executor.handle_parsing_errors = True
    
        # Prepare the prompt with query guidelines and formatting
        prompt_instructions_for_charts = \
"""
Let me explain the format in which you must respond to a query if it requests a chart or some visualization.
We support four types of charts: "line", "bar", "scatter", and "area" charts.
You must decide which chart you want to use.

1. For a line chart, append this format to your response:
{"line": {"columns": ["A", "B", "C", ...], "data": [25, 24, 10, ...]}}

2. For a bar chart, append this format to your response:
{"bar": {"columns": ["A", "B", "C", ...], "data": [25, 24, 10, ...]}}

3. For a scatter chart, append this format to your response:
{"scatter": {"columns": ["A", "B", "C", ...], "data": [25, 24, 10, ...]}}

4. For an area chart, append this format to your response:
{"area": {"columns": ["A", "B", "C", ...], "data": [25, 24, 10, ...]}}

Now, here's the query for you to work on: 
"""
        response = agent_executor.invoke({'input': prompt_instructions_for_charts + prompt})
        return response['output']
