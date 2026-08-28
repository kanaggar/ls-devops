from typing import Optional, Type, Any
from pydantic.v1 import BaseModel, Field
from crewai_tools import BaseTool
from tools.file_read_tool.load_file import FileDownloaderAndAnalyzer


class FixedFileReadToolSchema(BaseModel):
    """Input for FileReadTool."""

    pass


class FileReadToolSchema(FixedFileReadToolSchema):
    """Input for FileReadTool."""

    file_path: str = Field(..., description="Mandatory file path to read the file")


class FileReadTool(BaseTool, extra="allow"):
    name: str = "FileReadTool"
    description: str = "A tool that can be used to read a file's content."
    args_schema: Type[BaseModel] = FileReadToolSchema
    file_path: Optional[list[str]] = None
    dynamic_parameters: dict[str, str] = None

    def __init__(
        self, dynamic_parameters: dict = None, static_parameters=None, config=None
    ):
        super().__init__()
        self.config = config
        if dynamic_parameters is not None:
            self.dynamic_parameters = {
                param["key"]: param["value"] for param in dynamic_parameters
            }
            if self.dynamic_parameters.get("file_path"):
                self.file_path = self.dynamic_parameters.get("file_path")
                self.description = (
                    f"A tool that can be used to read {self.file_path}'s content."
                )
            self.args_schema = FixedFileReadToolSchema

    def _run(
        self,
        **kwargs: Any,
    ) -> Any:
        file_paths = kwargs.get("file_path", self.file_path)


        downloader_analyzer = FileDownloaderAndAnalyzer(
            s3_filepaths=file_paths,  config=self.config
        )
        return downloader_analyzer.download_and_analyze()
