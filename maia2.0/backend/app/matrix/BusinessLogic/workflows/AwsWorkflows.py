from datetime import datetime
import json
import uuid
from boto3.dynamodb.conditions import Key, Attr
from db.utils import DBUtils
import boto3
from boto3.dynamodb.types import TypeSerializer
from utils.constant import Entities, DBName


serializer = TypeSerializer()
# client = boto3.client(DBName.DYNAMODB)


class AwsWorkflows:
    # Create operations
    def __init__(self, workflows_tbl, config) -> None:
        self.db_config = workflows_tbl
        self.workflows_tbl = self.db_config.table
        self.config = config
        self.dbu = DBUtils()

    def construct_transact_items(self, table, serialized_items):
        transact_items = []
        for item in serialized_items:
            transact_items.append(
                {item.get("operation"): {"Item": item.get("data"), "TableName": table}}
            )
        return transact_items

    def create_tool(self, group, **attributes):
        id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        additional_details = {
            "createdAt": now,
            "updatedAt": now,
            "isDeleted": False,
            "itemType": "tool",
        }
        attributes.update(additional_details)
        item = self.dbu.format_item(
            Entities.GROUP, group, Entities.TOOL, id, **attributes
        )
        self.workflows_tbl.put_item(Item=item)
        return id

    def create_task(self, group, **attributes):
        id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        additional_details = {
            "createdAt": now,
            "updatedAt": now,
            "isDeleted": False,
            "itemType": "task",
        }
        attributes.update(additional_details)

        serialized_items = []
        task_item = self.dbu.format_item(
            Entities.GROUP, group, Entities.TASK, id, **attributes
        )
        serialized_items.append(
            {
                "operation": "Put",
                "data": {k: serializer.serialize(v) for k, v in task_item.items()},
            }
        )

        tools = attributes.get("tools")
        if tools:
            for tool in tools:
                tool_item = self.dbu.format_item(
                    Entities.TOOL, tool.get("id"), Entities.TASK, id
                )
                tool_item.update({"itemType": "taskTool"})
                serialized_items.append(
                    {
                        "operation": "Put",
                        "data": {
                            k: serializer.serialize(v) for k, v in tool_item.items()
                        },
                    }
                )

        context = attributes.get("context")

        if context:
            for context_id in context:
                context_item = self.dbu.format_item(
                    Entities.TASK, context_id, Entities.TASK, id
                )
                context_item.update({"itemType": "taskContext"})
                serialized_items.append(
                    {
                        "operation": "Put",
                        "data": {
                            k: serializer.serialize(v) for k, v in context_item.items()
                        },
                    }
                )

        agentId = attributes.get("agentId")

        if agentId:
            agent_item = self.dbu.format_item(
                Entities.AGENT, agentId, Entities.TASK, id
            )
            agent_item.update({"itemType": "taskAgent"})
            serialized_items.append(
                {
                    "operation": "Put",
                    "data": {k: serializer.serialize(v) for k, v in agent_item.items()},
                }
            )

        transact_items = self.construct_transact_items(
            self.config.WORKFLOWS_TBL, serialized_items
        )
        response = boto3.client(
            DBName.DYNAMODB, region_name= self.config.REGION
        ).transact_write_items(TransactItems=transact_items)

        if response.get("ResponseMetadata").get("HTTPStatusCode") == 200:
            return id
        else:
            return None

    def create_agent(self, group, **attributes):
        id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        additional_details = {
            "createdAt": now,
            "updatedAt": now,
            "isDeleted": False,
            "itemType": "agent",
        }
        attributes.update(additional_details)
        item = self.dbu.format_item(
            Entities.GROUP, group, Entities.AGENT, id, **attributes
        )
        response = self.workflows_tbl.put_item(Item=item)
        if response.get("ResponseMetadata").get("HTTPStatusCode") == 200:
            return id
        else:
            return None

    def create_workflow(self, group, **attributes):
        id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        additional_details = {
            "createdAt": now,
            "updatedAt": now,
            "isDeleted": False,
            "itemType": "workflow",
            "taskOrder": [task.get("id") for task in attributes.get("tasks")],
        }
        attributes.update(additional_details)
        serialized_items = []
        workflow_item = self.dbu.format_item(
            Entities.GROUP, group, Entities.WORKFLOW, id, **attributes
        )
        serialized_items.append(
            {
                "operation": "Put",
                "data": {k: serializer.serialize(v) for k, v in workflow_item.items()},
            }
        )

        # When tasks are found, we set the reference pk as task with the sk associated workflow
        tasks = attributes.get("tasks")
        if tasks:
            for task in tasks:
                task_item = self.dbu.format_item(
                    Entities.TASK, task.get("id"), Entities.WORKFLOW, id
                )
                task_item.update({"itemType": "workflowTask"})
                serialized_items.append(
                    {
                        "operation": "Put",
                        "data": {
                            k: serializer.serialize(v) for k, v in task_item.items()
                        },
                    }
                )
        # get table name from config, by passing config as param to this class
        transact_items = self.construct_transact_items(
            self.config.WORKFLOWS_TBL, serialized_items
        )

        response = boto3.client(
            DBName.DYNAMODB, region_name= self.config.REGION
        ).transact_write_items(TransactItems=transact_items)
        if response.get("ResponseMetadata").get("HTTPStatusCode") == 200:
            return id
        else:
            return None

    def create_session(self, group, **attributes):
        id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        additional_details = {
            "createdAt": now,
            "updatedAt": now,
            "isDeleted": False,
            "sessionMetadata": {},
            "status": "",
            "error": "",
            "itemType": "session",
        }
        attributes.update(additional_details)

        serialized_items = []
        session_item = self.dbu.format_item(
            Entities.GROUP, group, Entities.SESSION, id, **attributes
        )
        serialized_items.append(
            {
                "operation": "Put",
                "data": {k: serializer.serialize(v) for k, v in session_item.items()},
            }
        )
        workflow = attributes.get("workflow")
        if workflow:
            workflow_item = self.dbu.format_item(
                Entities.SESSION, id, Entities.WORKFLOW, workflow
            )
            workflow_item.update({"itemType": "sessionWorkflow"})
            serialized_items.append(
                {
                    "operation": "Put",
                    "data": {
                        k: serializer.serialize(v) for k, v in workflow_item.items()
                    },
                }
            )

        # get table name from config, by passing config as param to this class
        transact_items = self.construct_transact_items(
            self.config.WORKFLOWS_TBL, serialized_items
        )
        response = boto3.client(
            DBName.DYNAMODB, region_name= self.config.REGION
        ).transact_write_items(TransactItems=transact_items)

        if response.get("ResponseMetadata").get("HTTPStatusCode") == 200:
            return id
        else:
            return None

    # Retrieve operations
    def get_item(self, pk_prefix, pk_value, sk_prefix, sk_value):
        pk = f"{pk_prefix}#{pk_value}"
        sk = f"{sk_prefix}#{sk_value}"

        response = self.workflows_tbl.get_item(Key={"pk": pk, "sk": sk})
        item = response.get("Item")
        if item:
            return self.dbu.strip_prefix(item)
        return None

    # Retrieve operations by pk
    def get_items_by_pk(self, pk, sk_prefix):
        # TODO - To test get item insert workflow_id as pk item
        response = self.workflows_tbl.query(
            KeyConditionExpression=Key("pk").eq(pk) & Key("sk").begins_with(sk_prefix)
        )
        return response["Items"]

    def find_all_items(self, user_groups, sk_prefix):
        formatted_user_groups = self.dbu.format_user_groups(user_groups)
        result = []
        for group in formatted_user_groups:
            response = self.workflows_tbl.query(
                KeyConditionExpression=Key("pk").eq(group)
                & Key("sk").begins_with(sk_prefix)
            )
            result.extend(self.dbu.strip_prefix(item) for item in response["Items"])

        return result

    # Update operations
    def update_tool(self, group, tool, **attributes):
        pk = f"GROUP#{group}"
        sk = f"TOOL#{tool}"
        update_expression = "SET " + ", ".join(f"#{k}=:{k}" for k in attributes)
        expression_attribute_names = {f"#{k}": k for k in attributes}
        expression_attribute_values = {f":{k}": v for k, v in attributes.items()}
        self.workflows_tbl.update_item(
            Key={"pk": pk, "sk": sk},
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_attribute_names,
            ExpressionAttributeValues=expression_attribute_values,
        )
        return True

    def update_task(self, group, task, **attributes):
        pk = f"GROUP#{group}"
        sk = f"TASK#{task}"

        update_expressions = []
        expression_attribute_names = {}
        expression_attribute_values = {}

        # Update the attributes
        for k, v in attributes.items():
            update_expressions.append(f"#{k}=:{k}")
            expression_attribute_names[f"#{k}"] = k
            expression_attribute_values[f":{k}"] = v

        update_expression = "SET " + ", ".join(update_expressions)

        self.workflows_tbl.update_item(
            Key={"pk": pk, "sk": sk},
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_attribute_names,
            ExpressionAttributeValues=expression_attribute_values,
        )

        #  ignore task with group containing "GROUP" and delete remaining instances of TASK in sk
        self.delete_items_with_sk(self.workflows_tbl, f"TASK#{task}")

        # Update context, agent, and tool items
        tools = attributes.get("tools")
        if tools:
            for tool in tools:
                tool_item = self.dbu.format_item(
                    Entities.TOOL, tool.get("id"), Entities.TASK, task
                )
                tool_item.update({"itemType": "taskTool"})
                self.workflows_tbl.put_item(Item=tool_item)

        contexts = attributes.get("context")
        if contexts:
            for context_id in contexts:
                context_item = self.dbu.format_item(
                    Entities.TASK, context_id, Entities.TASK, task
                )
                context_item.update({"itemType": "taskContext"})
                self.workflows_tbl.put_item(Item=context_item)

        agentId = attributes.get("agentId")
        if agentId:
            agent_item = self.dbu.format_item(
                Entities.AGENT, agentId, Entities.TASK, task
            )
            agent_item.update({"itemType": "taskAgent"})
            self.workflows_tbl.put_item(Item=agent_item)

        return task

    def update_agent(self, group, agent, **attributes):
        pk = f"GROUP#{group}"
        sk = f"AGENT#{agent}"
        update_expression = "SET " + ", ".join(f"#{k}=:{k}" for k in attributes)
        expression_attribute_names = {f"#{k}": k for k in attributes}
        expression_attribute_values = {f":{k}": v for k, v in attributes.items()}
        self.workflows_tbl.update_item(
            Key={"pk": pk, "sk": sk},
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_attribute_names,
            ExpressionAttributeValues=expression_attribute_values,
        )

        return agent

    def update_workflow(self, group, workflow, **attributes):
        pk = f"GROUP#{group}"
        sk = f"WORKFLOW#{workflow}"

        update_expressions = []
        expression_attribute_names = {}
        expression_attribute_values = {}

        # Update the attributes
        for k, v in attributes.items():
            update_expressions.append(f"#{k}=:{k}")
            expression_attribute_names[f"#{k}"] = k
            expression_attribute_values[f":{k}"] = v

        # If 'tasks' is present, also update 'tasksOrder'
        if "tasks" in attributes:
            update_expressions.append("#taskOrder=:taskOrder")
            expression_attribute_names["#taskOrder"] = "taskOrder"
            expression_attribute_values[":taskOrder"] = [
                x.get("id") for x in attributes.get("tasks")
            ]

        update_expression = "SET " + ", ".join(update_expressions)

        self.workflows_tbl.update_item(
            Key={"pk": pk, "sk": sk},
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_attribute_names,
            ExpressionAttributeValues=expression_attribute_values,
        )

        self.delete_items_with_sk(self.workflows_tbl, f"WORKFLOW#{workflow}")
        tasks = attributes.get("tasks")
        if tasks:
            for task in tasks:
                task_item = self.dbu.format_item(
                    Entities.TASK,
                    task.get("id"),
                    Entities.WORKFLOW,
                    workflow,
                )
                task_item.update({"itemType": "workflowTask"})
                self.workflows_tbl.put_item(Item=task_item)
        return workflow

    def update_session(self, group, session, **attributes):
        pk = f"GROUP#{group}"
        sk = f"SESSION#{session}"
        update_expression = "SET " + ", ".join(f"#{k}=:{k}" for k in attributes)
        expression_attribute_names = {f"#{k}": k for k in attributes}
        expression_attribute_values = {f":{k}": v for k, v in attributes.items()}
        self.workflows_tbl.update_item(
            Key={"pk": pk, "sk": sk},
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_attribute_names,
            ExpressionAttributeValues=expression_attribute_values,
        )
        self.delete_items_with_pk(self.workflows_tbl, f"SESSION#{session}")
        workflow = attributes.get("workflow")
        if workflow:
            workflow_item = self.dbu.format_item(
                Entities.SESSION, session, Entities.WORKFLOW, workflow
            )
            workflow_item.update({"itemType": "sessionWorkflow"})
            self.workflows_tbl.put_item(Item=workflow_item)
        return session

    # Delete items
    def delete_items(self, table, sk):

        # identify the references of task
        entity_name = sk.split("#")[0]
        response = table.query(KeyConditionExpression=Key("pk").eq(sk))
        if response:
            if len(response["Items"]) > 0:
                ids = ", ".join(
                    f'{x.get("sk").split("#")[1]}' for x in response.get("Items")
                )
                return f"""This {sk} is being used as a reference to other {entity_name}s. Please delete the references before proceeding. TASK IDs: {ids}"""

        # identify the associations based on sk
        response = table.scan(FilterExpression=Key("sk").eq(sk))
        if response:
            items = response["Items"]
            transact_items = []
            for item in items:
                transact_items.append(
                    {
                        "Delete": {
                            "Key": {
                                "pk": serializer.serialize(item["pk"]),
                                "sk": serializer.serialize(item["sk"]),
                            },
                            "TableName": self.config.WORKFLOWS_TBL,
                        }
                    }
                )

            # Return true, If we don't have transact items
            if len(transact_items) == 0:
                return True
            response = boto3.client(
                DBName.DYNAMODB, region_name= self.config.REGION
            ).transact_write_items(TransactItems=transact_items)

            if response.get("ResponseMetadata").get("HTTPStatusCode") == 200:
                return True
            else:
                return None
        else:
            return None

    def delete_items_with_pk(self, table, key):
        # deleting primary key matches
        response = table.query(KeyConditionExpression=Key("pk").eq(key))
        items = response["Items"]

        transact_items = []
        for item in items:
            transact_items.append(
                {
                    "Delete": {
                        "Key": {
                            "pk": serializer.serialize(item["pk"]),
                            "sk": serializer.serialize(item["sk"]),
                        },
                        "TableName": self.config.WORKFLOWS_TBL,
                    }
                }
            )

        # Return true, If we don't have transact items
        if len(transact_items) == 0:
            return True
        response = boto3.client(
            DBName.DYNAMODB, region_name= self.config.REGION
        ).transact_write_items(TransactItems=transact_items)

        if response.get("ResponseMetadata").get("HTTPStatusCode") == 200:
            return True
        else:
            return None

    def delete_items_with_sk(self, table, key):
        # deleting sort key matches
        response = table.scan(FilterExpression=Key("sk").eq(key))
        if response:
            items = response["Items"]

            transact_items = []
            for item in items:
                if Entities.GROUP not in item["pk"]:
                    transact_items.append(
                        {
                            "Delete": {
                                "Key": {
                                    "pk": serializer.serialize(item["pk"]),
                                    "sk": serializer.serialize(item["sk"]),
                                },
                                "TableName": self.config.WORKFLOWS_TBL,
                            }
                        }
                    )

            # Return true, If we don't have transact items
            if len(transact_items) == 0:
                return True
            response = boto3.client(
                DBName.DYNAMODB, region_name= self.config.REGION
            ).transact_write_items(TransactItems=transact_items)

            if response.get("ResponseMetadata").get("HTTPStatusCode") == 200:
                return True
            else:
                return None
        else:
            return None

    def delete_tool(self, group, tool):
        pk = f"GROUP#{group}"
        sk_tool = f"TOOL#{tool}"

        response = self.delete_items(self.workflows_tbl, sk_tool)
        return response

    def delete_task(self, group, task):
        pk = f"GROUP#{group}"
        sk_task = f"TASK#{task}"

        response = self.delete_items(self.workflows_tbl, sk_task)
        return response

    def delete_agent(self, group, agent):
        pk = f"GROUP#{group}"
        sk_agent = f"AGENT#{agent}"

        response = self.delete_items(self.workflows_tbl, sk_agent)
        return response

    def delete_workflow(self, group, workflow):
        sk_workflow = f"WORKFLOW#{workflow}"
        response = self.delete_items(self.workflows_tbl, sk_workflow)
        return response

    def delete_session(self, group, session):
        pk = f"GROUP#{group}"
        sk_session = f"SESSION#{session}"
        response = self.delete_items(self.workflows_tbl, sk_session)
        return response
