from   tools.aidb_extraction_tool.aidb_extraction_tool import AIDBExtractionTool
from   tools.file_read_tool.file_read_tool import FileReadTool
from   tools.get_user_input_tool.get_user_input_tool import GetUserInputTool
from   tools.guardrails_extraction_tool.guardrails_extraction_tool import GuardrailsExtractionTool
from   tools.image_generation_tool.image_generation_tool import ImageGenerationTool
from   tools.internet_search_tool.search_tool import InternetSearchTool

tool_class_mapping = {
    'AIDBExtractionTool': AIDBExtractionTool,
    'FileReadTool': FileReadTool,
    'GetUserInputTool': GetUserInputTool,
    'GuardrailsExtractionTool': GuardrailsExtractionTool,
    'ImageGenerationTool': ImageGenerationTool,
    'InternetSearchTool': InternetSearchTool,
}
