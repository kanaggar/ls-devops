import json
from crewai import Crew, Process
from utils.task import Tasks
from utils.agent import Agents
from utils.upload_data_to_s3 import upload_json_to_s3
from crewai.telemetry import Telemetry
import logging
 
class AzureWorkflowExecutor:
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
    ):
        self.metadata = metadata
        self.sessionId = sessionId
        self.sessions_tbl = sessions_tbl
        self.config = config
 
    def start_execution(self):
        db_config = self.sessions_tbl.table
        try:
            db_config.db["sessions"].update_one({"_id": self.sessionId}, {"$set": {"status":"in progress"}})
            agents = Agents(self.metadata)
            agents_data, agents_detailed_info = agents.get_agents_from_tasks()
            tasks = Tasks(self.metadata["tasks"],agents_detailed_info).get_tasks()
 
            crew = Crew(
                agents= agents_data,
                tasks=tasks,
                process=Process.sequential,
                full_output=True,
                verbose=self.config.VERBOSE_MODE,
            )
 
            result = crew.kickoff()
 
            # Convert TaskOutput objects within tasks_outputs to dictionaries
            result["tasks_outputs"] = [task_output.__dict__ for task_output in result['tasks_outputs']]
 
            upload_json_to_s3(json.dumps(result), f"output/{self.sessionId}/result.json")
            db_config.db["sessions"].update_one({"_id": self.sessionId}, {"$set": {"status":"completed"}})
 
            return result
        except Exception as e:
            logging.error(str(e))
            db_config.db["sessions"].update_one({"_id": self.sessionId}, {"$set": {"status":"error"}})