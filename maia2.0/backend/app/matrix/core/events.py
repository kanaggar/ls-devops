from typing import Callable, Dict

from fastapi import FastAPI
from container import Container
from tools.tools_db_update import ToolsDbUpdate
from tools.tools_class_updater import ToolClassMapper
import os


DB_CONNECTION_STRING = os.environ.get("DB_CONNECTION_STRING")
DB_NAME = os.environ.get("MATRIX_DB_NAME")

global_configs: Dict[str, Container] = {}
get_global_config = {}
get_global_aws_repository = {}
database_config = {}


def create_start_app_handler(app: FastAPI) -> Callable:
    def start_app() -> None:
        try:
            global_config_container = Container()
            global_config_container.create()
            global_configs["global_config_container"] = global_config_container
            tools_update = ToolsDbUpdate(global_config_container.workflows_tbl, global_config_container.app_config.DEFAULT_GROUP)
            tools_update.main()
            ToolClassMapper().main()

        except Exception as e:
            raise ConnectionError(
                "Error occurred while connecting to database or performing a database operation."
            )

    return start_app
