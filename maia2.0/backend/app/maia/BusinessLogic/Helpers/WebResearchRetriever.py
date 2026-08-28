import http
import re
import ssl
from typing import List, Optional
from urllib.request import Request, urlopen
from loguru import logger

from langchain_community.retrievers.web_research import WebResearchRetriever as LangchainWebResearchRetriever
from langchain.callbacks.manager import CallbackManagerForRetrieverRun
from langchain_community.document_loaders import AsyncHtmlLoader
from langchain_community.document_loaders.async_html import default_header_template
from langchain_community.document_transformers import Html2TextTransformer
from langchain_google_community import GoogleSearchAPIWrapper
from langchain.schema import Document

from fake_useragent import UserAgent

# The following imports are only for the constructor
from langchain_core.vectorstores import VectorStore
from langchain_core.language_models import BaseLLM
from langchain_core.prompts import BasePromptTemplate
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain.chains.prompt_selector import ConditionalPromptSelector
from langchain.chains import LLMChain
from langchain_community.llms import LlamaCpp
from langchain_core.prompts import BasePromptTemplate, PromptTemplate
from langchain_core.output_parsers import BaseOutputParser

# Commented the below import since it was producing an error when building docker image
# from langchain.retrievers.web_research import DEFAULT_SEARCH_PROMPT, DEFAULT_LLAMA_SEARCH_PROMPT, QuestionListOutputParser


DEFAULT_LLAMA_SEARCH_PROMPT = PromptTemplate(
    input_variables=["question"],
    template="""<<SYS>> \n You are an assistant tasked with improving Google search \
results. \n <</SYS>> \n\n [INST] Generate THREE Google search queries that \
are similar to this question. The output should be a numbered list of questions \
and each should have a question mark at the end: \n\n {question} [/INST]""",
)

DEFAULT_SEARCH_PROMPT = PromptTemplate(
    input_variables=["question"],
    template="""You are an assistant tasked with improving Google search \
results. Generate THREE Google search queries that are similar to \
this question. The output should be a numbered list of questions and each \
should have a question mark at the end: {question}""",
)


class QuestionListOutputParser(BaseOutputParser[List[str]]):
    """Output parser for a list of numbered questions."""

    def parse(self, text: str) -> List[str]:
        lines = re.findall(r"\d+\..*?(?:\n|$)", text)
        return lines




class WebResearchRetriever(LangchainWebResearchRetriever):
    """
    A custom implementation of the WebResearchRetriever.

    It will allow us to:
    - ignore urls that are not text/html based
    - add additional arguments to the class
    - handle timeouts/errors if they still occur
    """
    verify_ssl: bool = True,
    topK: int = 1

    @classmethod
    def from_llm(
        cls,
        vectorstore: VectorStore,
        llm: BaseLLM,
        search: GoogleSearchAPIWrapper,
        prompt: Optional[BasePromptTemplate] = None,
        num_search_results: int = 1,
        text_splitter: RecursiveCharacterTextSplitter = RecursiveCharacterTextSplitter(
            chunk_size=1500, chunk_overlap=150
        ),
        verify_ssl: bool = True,
        topK: int = 4,
        trust_env: bool = False,
        allow_dangerous_requests: bool = False,
    ) -> "WebResearchRetriever":
        """Alternative constructor.

        This is pretty much the same as the parent's constructor, the only reason we are overriding
        it is to add our additional two arguments: `verify_ssl` and `topK`.

        Args:
            vectorstore: Vector store for storing web pages
            llm: llm for search question generation
            search: GoogleSearchAPIWrapper
            prompt: prompt to generating search questions
            num_search_results: Number of pages per Google search
            text_splitter: Text splitter for splitting web pages into chunks
            verify_ssl: Indicates whether to verify SSL certificates
            topK: Number of documents to return for each query when generating the final answer.
            trust_env: Whether to use the http_proxy/https_proxy env variables
                or check .netrc for proxy configuration
            allow_dangerous_requests: "WebResearchRetriever crawls URLs surfaced through "
                "the provided search engine. It is possible that some of those URLs "
                "will end up pointing to machines residing on an internal network, "
                "leading"
                "to an SSRF (Server-Side Request Forgery) attack. "
                "To protect yourself against that risk, you can run the requests "
                "through a proxy and prevent the crawler from accidentally crawling "
                "internal resources."
                "If've taken the necessary precautions, you can set "
                "`allow_dangerous_requests` to `True`."

        Returns:
            WebResearchRetriever
        """

        if not prompt:
            QUESTION_PROMPT_SELECTOR = ConditionalPromptSelector(
                default_prompt=DEFAULT_SEARCH_PROMPT,
                conditionals=[
                    (lambda llm: isinstance(llm, LlamaCpp), DEFAULT_LLAMA_SEARCH_PROMPT)
                ],
            )
            prompt = QUESTION_PROMPT_SELECTOR.get_prompt(llm)

        # Use chat model prompt
        llm_chain = LLMChain(
            llm=llm,
            prompt=prompt,
            output_parser=QuestionListOutputParser(),
        )

        return cls(
            vectorstore=vectorstore,
            llm_chain=llm_chain,
            search=search,
            num_search_results=num_search_results,
            text_splitter=text_splitter,
            verify_ssl=verify_ssl,
            topK=topK,
            trust_env=False,
            allow_dangerous_requests=True,
        )
    
    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun,
    ) -> List[Document]:
        """Search Google for documents related to the query input.

        Args:
            query: user query

        Returns:
            Relevant documents from all various urls.
        """
        # Get search questions
        result = self.llm_chain.invoke({"question": query})
        questions = result["text"]

        # Get urls
        urls_to_look = []
        for query in questions:
            # Google search
            search_results = self.search_tool(query, self.num_search_results)
            for res in search_results:
                if res.get("link", None):
                    urls_to_look.append(res["link"])

        # Relevant urls
        urls = set(urls_to_look)

        # Check for any new urls that we have not processed
        new_urls = list(urls.difference(self.url_database))

        # Load, split, and add new urls to vectorstore
        if new_urls:
            # Filter urls by type
            html_urls = self._filter_urls_by_type(new_urls)
            
            if len(html_urls) == 0:
                return []
            
            # Scrape content
            loader = AsyncHtmlLoader(html_urls, ignore_load_errors=True)
            html2text = Html2TextTransformer()

            # Load and split documents
            docs = loader.load()
            docs = list(html2text.transform_documents(docs))
            docs = self.text_splitter.split_documents(docs)
            self.vectorstore.add_documents(docs)
            self.url_database.extend(new_urls)

        # Search for relevant splits
        docs = []
        for query in questions:
            docs.extend(self.vectorstore.similarity_search(query, k=self.topK))

        # Get unique docs
        unique_documents_dict = {
            (doc.page_content, tuple(sorted(doc.metadata.items()))): doc for doc in docs
        }
        unique_documents = list(unique_documents_dict.values())
        return unique_documents
    
    def _filter_urls_by_type(self, urls: List[str]) -> List[str]:
        """
        Filter urls by type (html, pdf, doc, etc).
        We only want to keep text/html urls.
        
        :param urls: the list of urls to split
        :return: list of html_urls
        """

        # Prepare context to disable SSL verification if needed
        if self.verify_ssl:
            ctx = None
        else:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE

        # Get info on each URL
        headers = default_header_template
        headers["User-Agent"] = UserAgent().random
        
        html_urls = []
        for url in urls:
            try:
                req = Request(url, headers=headers)
                con = urlopen(req, timeout=15, context=ctx)
                doc_type = con.info()['content-type']

                if isinstance(con.info(), http.client.HTTPMessage) and 'text/html' in doc_type:
                    html_urls.append(url)

            except Exception as e:
                logger.error(f"Error while checking url type for '{url}':\n{e}")

        return html_urls