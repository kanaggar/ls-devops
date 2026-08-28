import uuid
from BusinessLogic.LlmParameters import LlmParameters
from DataAccess.KnowledgeBase.KnowledgeBase import KnowledgeBase


class LogModel:
    def __init__(
        self,
        llm_parameters: LlmParameters,
        prompt: str,
        answer: str,
        user,
        created_by,
        token_count,
        group,
        knowledge_base = None,
        scope: str = None,
    ) -> None:
        self.answer: str = answer
        self.kb_index: str = None if knowledge_base is None else knowledge_base.get("index")
        self.kb_name: str = None if knowledge_base is None else knowledge_base.get("index_name")
        self.max_tokens = llm_parameters.maxLength
        self.model: str = llm_parameters.modelId
        self.question: str = prompt
        self.session_id: str = str(uuid.uuid4())
        self.stop_sequences: list[str] = []
        self.temperature = llm_parameters.temperature
        self.top_k = llm_parameters.topK
        self.top_p = llm_parameters.topP
        self.user = user
        self.created_by: str = created_by
        self.token_count: int = token_count
        self.group: str = group
        self.scope = scope
