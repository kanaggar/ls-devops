from crewai_tools import BaseTool
from typing import Optional


class GetUserInputTool(BaseTool, extra="allow"):
    name: str = "GetUserInputTool"
    description: str = "Returns the input from the user."
    input_text: Optional[list[str]] = None
    dynamic_parameters: dict[str, str] = None

    def __init__(self, dynamic_parameters: dict = None, static_parameters=None, config=None):
        super().__init__()
        if dynamic_parameters is not None:
            self.dynamic_parameters = {
                param["key"]: param["value"] for param in dynamic_parameters
            }
            if self.dynamic_parameters.get("input_text"):
                self.input_text = self.dynamic_parameters.get("input_text")

    def _run(self) -> str:
        return self.input_text
