class Platform:
    AWS = "aws"
    AZURE = "azure"


class LlmInitializationModule:
    AWS_LLM_BEDROCK = "AwsLlmBedrock"
    AWS_LLM_CHAT_BEDROCK="AwsLlmChatBedrock"
    AZURE_LLM="AzureLlms"
    AWS_IMAGE_GENERATION_LLM="AwsImageGeneration"
    AZURE_IMAGE_GENERATION_LLM = "AzureImageGeneration"


class ConversationScope:
    INTERNET_SEARCH = "internet-search"
    IN_SESSION = "in-session"
    IMAGE_GENERATION = "image-generation"
    IN_SESSION_IMAGE = "in-session-image"
    KNOWLEDGE_BASE = "knowledge-base"
    DATABASE = "database"
    TRANSLATION = "document-translation"
   
class S3Paths:
    CHAT_KB = "chat/knowledge-base/"
    CHAT_IN_SESSION= "chat/in-session/"
