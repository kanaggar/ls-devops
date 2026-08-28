import json
from typing import Awaitable, AsyncIterable
from loguru import logger
from DataAccess.Log.LogModel import LogModel
from langchain.chains import LLMChain
from langchain.chains import ConversationalRetrievalChain
from langchain.memory import ConversationSummaryBufferMemory
from langchain.prompts import PromptTemplate
from langchain.schema import Document
from langchain_community.vectorstores import FAISS
from langchain.agents.agent_toolkits import create_retriever_tool
from langchain_community.docstore import InMemoryDocstore
from langchain_google_community import GoogleSearchAPIWrapper
from BusinessLogic.Helpers.WebResearchRetriever import WebResearchRetriever
from faiss import IndexFlatL2
import asyncio
from BusinessLogic.Config import AwsConfig
from BusinessLogic.LlmService.CustomCallbackHandlers import CustomAsyncIteratorCallbackHandler, CustomInternetSearchCallbackHandler
from BusinessLogic.LlmParameters import AwsLlmChatBedrock, LlmParameters, AzureImageGeneration
from BusinessLogic.Constants import LlmInitializationModule, ConversationScope
from utils.token_counters import token_counter
from langchain_core.messages import HumanMessage
import botocore.exceptions
import warnings
from openai import BadRequestError


class LlmService:
    def __init__(self, llm, config : AwsConfig, claude_model_id: str = None) -> None:
        self.verbose_mode = self.config.VERBOSE_MODE
        self.claude_model_id = claude_model_id
        self.llm = llm
        self.index_memory = ConversationSummaryBufferMemory(
            llm=llm,
            max_token_limit=1024,
            return_messages=True,
            memory_key="chat_history",
            output_key="answer",
        )
        self.return_source_documents = True
        self.document_retriever_for_single_doc = None
        self.previous_single_doc = None
        self.config = config

    async def wrap_done(self, fn: Awaitable, event: asyncio.Event):
        try:
            return await fn
        except Exception as e:
            logger.error(f'Exception: {e}')
        finally:
            event.set()

    async def get_regular_answer(
        self,
        llm_parameters,
        chat_history: list[dict],
        prompt: str,
        user_id,
        scope,
        overrides,
        group,
        created_by,
        global_config,
    ) -> AsyncIterable[str]:
        template = self.template_builder(llm_parameters, chat_history, prompt)
        async for token in self.stream(
            template,
            user_id,
            scope,
            overrides,
            group,
            llm_parameters,
            created_by
        ):
            yield token

    async def get_document_answer(
        self,
        document_retriever,
        group,
        overrides,
        scope,
        llm_parameters: LlmParameters,
        conversation_history,
        prompt: str,
        session_id,
        created_by,
        user_id=None,
        in_session: bool = False,
    ):
        if in_session:
            filtered_docs = await document_retriever.get_vector_store_retriever(
                prompt,
                llm_parameters.topK,
                llm_parameters.scoreThreshold,
                session_id,
                user_id,
                True,
            )
        else:
            filtered_docs = await document_retriever.get_vector_store_retriever(
                prompt,
                llm_parameters.topK,
                llm_parameters.scoreThreshold,
                session_id,
                None,
                False,
            )

        prompt_template = self.get_prompt_template_with_context(llm_parameters)
        chat_history = self.chat_history_builder(conversation_history)
        conversation = self.create_conversational_chain(prompt_template)
        context = self.context_builder(filtered_docs)
        
        async for token in self.conversational_stream(
            conversation,
            group,
            created_by,
            overrides,
            scope,
            user_id,
            llm_parameters,
            prompt,
            chat_history,
            context,
            filtered_docs
        ):
            yield token

    async def get_sql_retriever_tool(self, few_shots, embeddings):
        few_shot_docs = [
            Document(page_content=question, metadata={"sql_query": few_shots[question]})
            for question in few_shots.keys()
        ]
        vector_db = await FAISS.afrom_documents(few_shot_docs, embeddings)
        retriever = vector_db.as_retriever()

        tool_description = """
            This tool will help you understand similar examples to adapt them to the user question.
            Input to this tool should be the user question.
            """

        retriever_tool = create_retriever_tool(
            retriever, name="sql_get_similar_examples", description=tool_description
        )

        return retriever_tool

    async def post_processing(
        self,
        log_response,
        query,
        user_id,
        scope,
        overrides,
        group,
        llm_parameters: LlmParameters,
        created_by: str,
        token_count: int = None
    ):
        from core.events import (
            global_configs,
        )  # importing in function to avoid circular dependencies

        global_config = global_configs.get("global_config_container")
        knowledge_base = None

        if scope == ConversationScope.IN_SESSION_IMAGE:
            # Only keep the user's prompt (for logging), remove the image base64 string
            query = query[0].content[1].get('text')
        
        elif scope == ConversationScope.KNOWLEDGE_BASE:
            knowledge_base = {
                "index": overrides.get("KB_IDX"),
                "index_name": overrides.get("KB_IDX_NAME"),
            }
        log_model = LogModel(
            llm_parameters=llm_parameters, 
            prompt=query,
            answer=log_response, 
            user=user_id, 
            knowledge_base=knowledge_base, 
            scope=scope,
            created_by=created_by,
            token_count=token_count,
            group=group
        )

        loop = asyncio.get_event_loop()
        db_response = await loop.run_in_executor(
            None, global_config.factory.create_log_repository().log, log_model
        )
        if not db_response.get("ResponseMetadata").get("HTTPStatusCode") == 200:
            raise Exception
        else:
            return

    async def stream(
        self,
        template,
        user_id,
        scope,
        overrides,
        group,
        llm_parameters,
        created_by
    ) -> AsyncIterable[str]:
        callback = CustomAsyncIteratorCallbackHandler()
        self.llm.callbacks = [callback]
        task = asyncio.create_task(
            self.wrap_done(fn=self.llm.ainvoke(input=template), event=callback.done),
        )
        async for token in callback.aiter():
            yield token
        response = await task
        # Use the specified LLM class from model_config to avoid hardcoding enum values for model names.
        if (
            llm_parameters.model_config.get("class")
            == LlmInitializationModule.AWS_LLM_BEDROCK
        ):
            log_content = response
        else:
            log_content = response.content
        token_count = token_counter(self.config, llm_parameters, scope, callback.prompts, callback.responses)
        await self.post_processing(
            log_content,
            template,
            user_id,
            scope,
            overrides,
            group,
            llm_parameters,
            created_by,
            token_count
        )
        if scope != ConversationScope.IN_SESSION_IMAGE:
            yield json.dumps({"source_documents": [], "token_count": token_count})

    async def conversational_stream(
        self,
        conversation,
        group,
        created_by,
        overrides,
        scope,
        user_id,
        llm_parameters,
        prompt,
        chat_history,
        context,
        filtered_docs
    ):
        callback = CustomAsyncIteratorCallbackHandler()
        self.llm.callbacks = [callback]
        task = asyncio.create_task(
            self.wrap_done(
                fn=conversation.ainvoke(
                    input = {"chat_history": chat_history,
                             "context" : context,
                             "question" : prompt}
                ),
                event=callback.done,
            )
        )
        async for token in callback.aiter():
            yield token
        response = await task
        serializable_documents = [
            doc.to_dict() if hasattr(doc, "to_dict") else doc.__dict__
            for doc in filtered_docs
        ]
        token_count = token_counter(self.config, llm_parameters, scope, callback.prompts, callback.responses)
        yield json.dumps({"source_documents": serializable_documents, "token_count": token_count})
        await self.post_processing(
            response.get("text"),
            prompt,
            user_id,
            scope,
            overrides,
            group,
            llm_parameters,
            created_by,
            token_count
        )

    async def get_internet_answer(
        self,
        llm_parameters: LlmParameters,
        embeddings,
        embeddings_dimension: int,
        prompt: str,
        secrets: tuple,
        num_search_results,
        chat_hist,
        scope,
    ):

        search = GoogleSearchAPIWrapper(
            google_api_key=secrets[0], google_cse_id=secrets[1]
        )
        index = IndexFlatL2(embeddings_dimension)
        vectorstore = FAISS(embeddings, index, InMemoryDocstore({}), {})
        callback = CustomInternetSearchCallbackHandler()
        self.llm.callbacks = [callback]
        web_retriever = WebResearchRetriever.from_llm(
            vectorstore=vectorstore,
            llm=self.llm,
            num_search_results=num_search_results,
            search=search,
            verify_ssl=False,
            topK=llm_parameters.topK,
        )

        conversation = self.create_conversational_retrieval_chain(web_retriever)
        conversation.combine_docs_chain.llm_chain.prompt = (
            self.get_prompt_template_with_context(llm_parameters, True)
        )
        chat_history = self.chat_history_builder(chat_hist)

        # TODO: Replace the asyncio event loop usage with async boto3 for better performance and non-blocking I/O operations.
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            conversation.invoke,
            {"question": prompt, "chat_history": chat_history},
        )
        token_count = token_counter(self.config, llm_parameters, scope, callback.prompts, callback.responses)
        return {
            "data": {
                "answer": response["answer"],
                "source_documents": response["source_documents"],
                "token_count": token_count,
            }
        }

    async def get_image_answer(
        self, llm_parameters: LlmParameters, prompt: str
    ) -> dict:
        if isinstance(llm_parameters, AzureImageGeneration):
            return await self.get_dalle_response(llm_parameters, prompt)
        else:
            return await self.get_stable_diffusion_response(llm_parameters, prompt)
            
    async def get_stable_diffusion_response(self, llm_parameters: LlmParameters, prompt: str) -> dict:
        image_width, image_height = llm_parameters.image_size.split("x")
        body = {
            "text_prompts": [{"text": prompt}],
            "width": int(image_width),
            "height": int(image_height),
            "cfg_scale": llm_parameters.cfg_scale,
            "style_preset": llm_parameters.image_style,
        }
        try:
            llm = llm_parameters.llm_initializer()
            result = llm.invoke_model(
                modelId=llm_parameters.modelId, body=json.dumps(body)
            )

            json_response = json.loads(result["body"].read())

            image_base64 = json_response["artifacts"][0]["base64"]

            return {
                "answer": "",
                "image_base64": image_base64,
            }
        except botocore.exceptions.ClientError as error:
            logger.error(f'Client error: {error}')
            if "invalid_prompts" in error.response["Error"]["Message"]:
                return {
                    "answer": "Need to change the prompt since it contains filtered words"
                }
            return error

    async def get_dalle_response(self, llm_parameters: LlmParameters, prompt: str) -> dict:
        dalle_client = llm_parameters.llm_initializer()

        try:
            result = dalle_client.images.generate(
                prompt=prompt,
                n=1,
                size=llm_parameters.image_size,
                style=llm_parameters.image_style,
                quality=llm_parameters.image_quality,
                response_format="b64_json"
            )

            json_response = json.loads(result.model_dump_json())
            image_base64 = json_response["data"][0]["b64_json"]
            answer = ""
        except BadRequestError as e:
            answer = str(e)
            image_base64 = ""
        
        return {
            "answer": answer,
            "image_base64": image_base64,
        }
    
    async def get_image_analysis_answer(
        self,
        llm_parameters: AwsLlmChatBedrock,
        image_base64: str,
        prompt: str,
        user_id: str,
        scope: str,
        group: str,
        created_by: str,
    ):

        messages = [
            HumanMessage(
                content=[
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"{image_base64}",
                        },
                    },
                    {"type": "text", "text": f"{prompt}"},
                ]
            )
        ]

        async for token in self.stream(
            template=messages,
            user_id=user_id,
            scope=scope,
            overrides=None,
            group=group,
            llm_parameters=llm_parameters,
            created_by=created_by
        ):
            yield token

    def create_conversational_chain(self, prompt_template):
        logger.info('Creating a conversational chain')
        #Hides LLMChain's DeprecationWarning 
        warnings.filterwarnings(
            "ignore",
            category=DeprecationWarning,
            message="langchain_core._api.deprecation"
        )
        conversation = LLMChain(llm=self.llm, verbose=self.verbose_mode , prompt=prompt_template)
        return conversation
    
    def create_conversational_retrieval_chain(self, retriever):
        logger.info('Creating a conversational chain')
        return ConversationalRetrievalChain.from_llm(
            llm=self.llm,
            retriever=retriever,
            memory=self.index_memory,
            return_source_documents=self.return_source_documents,
            verbose=self.verbose_mode,
        )


    # Source: from langchain.chains.conversational_retrieval.promptsx
    def get_prompt_template_with_context(
        self, llm_parameters: LlmParameters, internet_search: bool = False
    ) -> PromptTemplate:

        logger.info('Building the prompt template')
        if internet_search:
            genericTemplate = self.config.SYSTEM_PROMPTS["INTERNET_CONTEXT_PROMPT"]
        else:
            genericTemplate = self.config.SYSTEM_PROMPTS["DOCUMENT_CONTEXT_PROMPT"]

        if llm_parameters.modelId == self.claude_model_id:
            template = f"""Human: {genericTemplate}
                        Assistant:"""
        else:
            template = f"""{genericTemplate}
                        Helpful Answer:"""

        return PromptTemplate.from_template(template)

    def template_builder(self, llm_parameters, chat_history, prompt):

        chat_hist = self.chat_history_builder(chat_history)

        if llm_parameters.modelId == self.claude_model_id:
            template = self.config.SYSTEM_PROMPTS["CLAUDE_CHAT_PROMPT"].format(prompt=prompt, chat_hist=chat_hist)
        else:
            template = self.config.SYSTEM_PROMPTS["GENERIC_CHAT_PROMPT"].format(prompt=prompt, chat_hist=chat_hist)
        return template

    def chat_history_builder(self, chat_history):
        logger.info('Building the chat history')
        chat_hist = ""

        for chat in chat_history:
            if chat.get("Human") and chat.get("AI"):
                chat_hist = (
                    chat_hist
                    + "Human : "
                    + chat.get("Human")
                    + "AI : "
                    + chat.get("AI")
                )
            else:
                raise ValueError("Incomplete chat history object.")

        return chat_hist

    def context_builder(self,filtered_docs):
        logger.info('Building the context')
        context = ""
        for doc in filtered_docs:
            context += doc.page_content + "\n----------------------------------------------------------------------------------------------------\n"

        return context
