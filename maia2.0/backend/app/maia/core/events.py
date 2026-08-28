from typing import Callable, Dict
from loguru import logger
from fastapi import FastAPI
from BusinessLogic.Container import Container

global_configs: Dict[str, Container] = {}


def create_start_app_handler(app: FastAPI) -> Callable:
    def start_app() -> None:
        try:
            global_config_container = Container()
            global_config_container.create()
            global_configs["global_config_container"] = global_config_container

        except Exception as e:
            logger.error(f"Error occurred during app start: {str(e)}.")
            raise RuntimeError(
                f"Error occurred during app start: {str(e)}."
            )

    return start_app
