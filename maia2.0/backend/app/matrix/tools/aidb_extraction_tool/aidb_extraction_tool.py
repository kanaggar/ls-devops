from crewai_tools import BaseTool
from typing import Optional


class AIDBExtractionTool(BaseTool, extra="allow"):
    name: str = "AIDBExtractionTool"
    description: str = "Extracts and returns the metadata from the Approved Images Database."
    input_aidb_metadata: Optional[list[str]] = None
    dynamic_parameters: dict[str, str] = None

    def __init__(self, dynamic_parameters: dict = None, static_parameters=None, config=None):
        super().__init__()
        if dynamic_parameters is not None:
            self.dynamic_parameters = {
                param["key"]: param["value"] for param in dynamic_parameters
            }
            if self.dynamic_parameters.get("input_aidb_metadata"):
                self.input_aidb_metadata = self.dynamic_parameters.get("input_aidb_metadata")

    def _run(self) -> str:
        return self.input_aidb_metadata
