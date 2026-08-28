from crewai_tools import BaseTool
from typing import Optional


class GuardrailsExtractionTool(BaseTool, extra="allow"):
    name: str = "GuardrailsExtractionTool"
    description: str = "Extracts and returns the relevant guardrail strings."
    input_image_guardrails: Optional[list[str]] = None
    dynamic_parameters: dict[str, str] = None

    def __init__(self, dynamic_parameters: dict = None, static_parameters=None, config=None):
        super().__init__()
        if dynamic_parameters is not None:
            self.dynamic_parameters = {
                param["key"]: param["value"] for param in dynamic_parameters
            }
            if self.dynamic_parameters.get("input_image_guardrails"):
                self.input_image_guardrails = self.dynamic_parameters.get("input_image_guardrails")

    def _run(self) -> str:
         return self.input_image_guardrails 
