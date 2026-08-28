from typing import Dict, List, Any, Optional
from uuid import UUID
from langchain.callbacks import AsyncIteratorCallbackHandler
from langchain.callbacks.base import BaseCallbackHandler
from langchain_core.messages import BaseMessage
from langchain_core.outputs import LLMResult


class CustomAsyncIteratorCallbackHandler(AsyncIteratorCallbackHandler):
    """
    A custom implementation of the AsyncIteratorCallbackHandler.

    It will allow us to:
    - store all messages sent internally by Langchain
    - store all responses received from the LLM
    - add additional arguments to the class
    """
    def __init__(self):
        super().__init__()
        
        self.prompts = []
        self.responses = []
        
    async def on_llm_start(
        self, serialized: Dict[str, Any], prompts: List[str], **kwargs: Any
    ) -> None:
        self.prompts.append(prompts[0])
        
        await super().on_llm_start(serialized, prompts, **kwargs)
        
    async def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        self.responses.append(response.generations[0][0])
        
        await super().on_llm_end(response, **kwargs)


class CustomInternetSearchCallbackHandler(BaseCallbackHandler):
    """
    A custom implementation of the BaseCallbackHandler.

    It will allow us to:
    - store all messages sent internally by Langchain
    - store all responses received from the LLM
    - add additional arguments to the class
    """
    def __init__(self):
        super().__init__()
        
        self.prompts = []
        self.responses = []
    
    async def on_chat_model_start(
        self,
        serialized: Dict[str, Any],
        messages: List[List[BaseMessage]],
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> Any:
        self.prompts.append(messages[0][0])
    
    async def on_llm_end(
        self,
        response: LLMResult,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        **kwargs: Any,
    ) -> None:
        self.responses.append(response.generations[0][0])