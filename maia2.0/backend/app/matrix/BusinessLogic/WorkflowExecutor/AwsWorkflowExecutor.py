import json
from typing import Optional
from crewai import Crew, Process
from utils.task import Tasks
from utils.agent import Agents
from utils.upload_data_to_s3 import upload_json_to_s3
from crewai.telemetry import Telemetry
import logging
import utils.fetch_helper as fetch_helper
from utils.constant import S3WorkflowSessionScope, SessionStatusTypes, S3WorkflowSessionRootFolder


class AwsWorkflowExecutor:
    def noop(*args, **kwargs):
        pass

    for attr in dir(Telemetry):
        if callable(getattr(Telemetry, attr)) and not attr.startswith("__"):
            setattr(Telemetry, attr, noop)

    def __init__(
        self,
        sessions_tbl,
        config,
        metadata: dict = None,
        sessionId: str = None,
        group:  Optional[str] = None,
        updatedBy: str = None,
        userId: str = None,
    ):
        self.metadata = metadata
        self.sessionId = sessionId
        self.sessions_tbl = sessions_tbl
        self.config = config
        self.group = group
        self.updatedBy = updatedBy
        self.userId = userId

    def start_execution(self, global_config):
        sessions_tbl = self.sessions_tbl.table
        try:
            fetch_helper.update_session_status(
                sessions_tbl,
                self.group,
                self.sessionId,
                SessionStatusTypes.IN_PROGRESS,
                self.metadata,
                self.updatedBy
            )
            agents = Agents(self.metadata, self.config , global_config)
            agents_data, agents_detailed_info = agents.get_agents_from_tasks()
            tasks = Tasks(
                self.metadata["tasks"], agents_detailed_info, self.sessionId, self.userId, self.group, self.config, global_config 
            ).get_tasks()
            
            crew = Crew(
                agents=agents_data,
                tasks=tasks,
                process=Process.sequential,
                full_output=True,
                verbose=self.config.VERBOSE_MODE,
            )
            result = crew.kickoff()
            # Convert TaskOutput objects within tasks_outputs to dictionaries
            result["tasks_outputs"] = [
                task_output.__dict__ for task_output in result["tasks_outputs"]
            ]

            upload_json_to_s3(
                json.dumps(result), f"{S3WorkflowSessionRootFolder.WORKFLOW_SESSIONS_PATH}/{self.group}/{self.userId}/{self.sessionId}/{S3WorkflowSessionScope.OUTPUT}/result.json", self.config
            )
            fetch_helper.update_session_status(
                sessions_tbl,
                self.group,
                self.sessionId,
                SessionStatusTypes.COMPELETED,
                self.metadata,
                self.updatedBy
            )
            session_log = global_config.factory.create_workflows_log_service()
            session_log.log_to_db(
                    self.group,
                    self.sessionId,
                    self.userId,
                    self.updatedBy
                )
            return result
        except Exception as e:
            logging.error(str(e))
            fetch_helper.update_session_status(
                sessions_tbl,
                self.group,
                self.sessionId,
                SessionStatusTypes.ERROR,
                self.metadata,
                self.updatedBy
            )
