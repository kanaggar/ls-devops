from langchain.callbacks.base import BaseCallbackHandler
from langchain.schema import LLMResult
from queue import Empty, SimpleQueue
from typing import Any, Dict, List, Union


class StreamingCallbackHandler(BaseCallbackHandler):
    """
    Source:https://stackoverflow.com/questions/76057076/how-to-stream-agents-response-in-langchain
    """
    def __init__(self, streaming_queue: SimpleQueue, streaming_finished_token: object):
        self.streaming_queue = streaming_queue
        self.streaming_finished_token = streaming_finished_token
        self.run_ids_to_ignore = []

    def on_llm_start(
        self, serialized: Dict[str, Any], prompts: List[str], **kwargs: Any
    ) -> None:
        """
        Run when LLM starts running.
        
        Prevent streaming of reasoning steps/intermediate llm calls.
        Clean the queue.
        """
        # For get_internet_answer(): Avoid streaming reasoning steps/intermediate llm calls
        if prompts[0].startswith('Human: You are an assistant tasked with improving Google search results.'):
            self.run_ids_to_ignore.append(kwargs.get('run_id'))

        if prompts[0].startswith('Human: Progressively summarize the lines of conversation provided'):
            self.run_ids_to_ignore.append(kwargs.get('run_id'))
        
        # For get_document_answer(): Avoid streaming reasoning steps/intermediate llm calls
        if prompts[0].startswith('Human: Given the following conversation and a follow up question, rephrase the follow up question to be a standalone question'):
            self.run_ids_to_ignore.append(kwargs.get('run_id'))

    def on_llm_new_token(self, token: str, **kwargs: Any) -> None:
        """Run on new LLM token. Only available when streaming is enabled."""
        if kwargs.get('run_id') in self.run_ids_to_ignore:
            return
        
        self.streaming_queue.put(token)

    def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        """Run when LLM ends running."""
        if kwargs.get('run_id') in self.run_ids_to_ignore:
            return
        
        self.streaming_queue.put(self.streaming_finished_token)

    def on_llm_error(
        self, error: Union[Exception, KeyboardInterrupt], **kwargs: Any
    ) -> None:
        """Run when LLM errors."""
        self.streaming_queue.put(self.streaming_finished_token)
