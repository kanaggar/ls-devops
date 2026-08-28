from textwrap import dedent
from crewai import Task
from tools.tool_imports import tool_class_mapping
from tools.internet_search_tool.search_tool import InternetSearchTool
from tools.image_generation_tool.image_generation_tool import ImageGenerationTool


class Tasks:
    def __init__(self, task_metadata: dict, agents_detailed_info, session_id, user_id, group, config, global_config):
        self.task_metadata = task_metadata
        self.agents_detailed_info = agents_detailed_info
        self.task_object_info = {}
        self.session_id = session_id
        self.user_id = user_id
        self.group = group
        self.config = config
        self.global_config = global_config

    def get_context_tasks(self, context_ids):
        context_tasks = []
        for id in context_ids:
            id = "task_" + str(id)
            if self.task_object_info.get(id):
                context_tasks.append(self.task_object_info.get(id))
        return context_tasks

    def create_task(self, task_data):
        context_tasks = None
        task_tools = []

        if task_data.get("agent"):
            agent_id = f"agent_{task_data['agent']['sk']}"
            if "tools" in task_data:
                for tool in task_data["tools"]:
                    tool_class = tool_class_mapping[tool["name"]]
                    if tool_class == InternetSearchTool:
                        task_tools.append(tool_class(self.config).tool)
                    elif tool_class == ImageGenerationTool:
                        task_tools.append(
                            tool_class(
                                agent_llm=task_data['agent']['llm'],
                                task_id=task_data.get("sk"),
                                session_id=self.session_id,
                                user_id = self.user_id,
                                group = self.group,
                                config=self.config,
                                global_config=self.global_config
                            )
                        )
                    else:
                        dynamic_parameters = tool.get("parameters", {}).get(
                            "dynamic_parameters", {}
                        )
                        static_parameters = tool.get("parameters", {}).get(
                            "static_parameters", {}
                        )
                        task_tools.append(
                            tool_class(
                                dynamic_parameters=dynamic_parameters,
                                static_parameters=static_parameters,
                                config=self.config,
                            )
                        )

            if task_data.get("context"):
                context_tasks = self.get_context_tasks(task_data.get("context"))
                return Task(
                    description=dedent(task_data["description"]),
                    expected_output=dedent(task_data["expectedOutput"]),
                    agent=self.agents_detailed_info.get(agent_id),
                    context=context_tasks,
                    tools=task_tools,
                )
            else:
                return Task(
                    description=dedent(task_data["description"]),
                    expected_output=dedent(task_data["expectedOutput"]),
                    agent=self.agents_detailed_info.get(agent_id),
                    async_execution=task_data["asyncExecution"],
                    tools=task_tools,
                )
        else:
            if task_data.get("context"):
                context_tasks = self.get_context_tasks(task_data.get("context"))
                return Task(
                    description=dedent(task_data["description"]),
                    expected_output=dedent(task_data["expectedOutput"]),
                    context=context_tasks,
                    tools=task_tools,
                )
            else:
                return Task(
                    description=dedent(task_data["description"]),
                    expected_output=dedent(task_data["expectedOutput"]),
                    tools=task_tools,
                )

    def get_tasks(self):
        tasks = []
        for task in self.task_metadata:
            if task:
                task_id = task["sk"]
                if not self.task_object_info.get(task_id):
                    task_object = self.create_task(task_data=task)
                    self.task_object_info["task_" + str(task["sk"])] = task_object
                    tasks.append(task_object)
        return tasks
