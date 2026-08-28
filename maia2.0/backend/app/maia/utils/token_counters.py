import tiktoken
from anthropic import Anthropic
from BusinessLogic.Constants import LlmInitializationModule, ConversationScope


class TokenCounter:
    def count_tokens() -> int:
        raise NotImplementedError()


class OpenAiTokenCounter(TokenCounter):
    def __init__(self, model_id):
        try:
            self.encoding = tiktoken.encoding_for_model(model_id)
        except KeyError:
            self.encoding = tiktoken.get_encoding('cl100k_base')

    def count_tokens(self, prompt_list: list, response_list: list) -> int:
        total_tokens = 0
        combined_texts = prompt_list + [response.content for response in response_list]
        total_tokens += sum(len(self.encoding.encode(text)) for text in combined_texts)
        return total_tokens


class AnthropicTokenCounter(TokenCounter):
    def __init__(self):
        self.client = Anthropic()

    def count_tokens(self, prompt_list: list, response_list: list) -> int:
        total_tokens = 0

        if all(hasattr(response, 'usage_metadata') for response in response_list):
            total_tokens += sum(response.usage_metadata['total_tokens'] for response in response_list)
        else:
            combined_texts = prompt_list + [response.content for response in response_list]
            total_tokens += sum(self.client.count_tokens(text) for text in combined_texts)

        return total_tokens


class TokenCounterFactory:
    @staticmethod
    def get_token_counter(config, llm_parameters):
        model_class = llm_parameters.model_config.get('class')
        model_id = llm_parameters.modelId

        if model_class == LlmInitializationModule.AZURE_LLM:
            return OpenAiTokenCounter(model_id)
        elif model_class in {LlmInitializationModule.AWS_LLM_BEDROCK, LlmInitializationModule.AWS_LLM_CHAT_BEDROCK}:
            if model_id == config.MODEL_ID_CLAUDE:
                return AnthropicTokenCounter()
        return None


def token_counter(config, llm_parameters, scope, prompts: list, responses: list) -> int:
    if not responses:
        return 0
    
    if hasattr(responses[0], 'message'):
        prompt_list = [prompt.content for prompt in prompts] if scope == ConversationScope.INTERNET_SEARCH else prompts
        response_list = [response.message for response in responses]

        if not prompt_list and not response_list:
            return 0

        counter = TokenCounterFactory.get_token_counter(config, llm_parameters)
        if counter:
            return counter.count_tokens(prompt_list, response_list)
    
    return 0