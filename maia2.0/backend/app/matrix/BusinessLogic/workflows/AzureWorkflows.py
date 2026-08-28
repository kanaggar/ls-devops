from boto3.dynamodb.conditions import Key, Attr
from db.utils import DBUtils
from utils.constant import Entities


class AzureWorkflows:
    # Create operations
    def __init__(self, workflows_tbl) -> None:
        self.db_config = workflows_tbl
        self.workflows_tbl = self.db_config.workflows_tbl.table
        self.dbu = DBUtils()

    def create_tool(self, group, tool, **attributes):
        item = self.dbu.format_item(
            Entities.GROUP, group, Entities.TOOL, tool, **attributes
        )
        self.workflows_tbl.put_item(Item=item)

    def create_task(self, group, task, context=[], agent=None, tools=[], **attributes):
        task_item = self.dbu.format_item(
            Entities.GROUP, group, Entities.TASK, task, **attributes
        )
        self.workflows_tbl.put_item(Item=task_item)

        for c in context:
            context_item = self.dbu.format_item(Entities.TASK, c, Entities.TASK, task)
            self.workflows_tbl.put_item(Item=context_item)

        if agent:
            agent_item = self.dbu.format_item(
                Entities.AGENT, agent, Entities.TASK, task
            )
            self.workflows_tbl.put_item(Item=agent_item)

        for tool in tools:
            tool_item = self.dbu.format_item(Entities.TOOL, tool, Entities.TASK, task)
            self.workflows_tbl.put_item(Item=tool_item)

    def create_agent(self, group, agent, **attributes):
        item = self.dbu.format_item(
            Entities.GROUP, group, Entities.AGENT, agent, **attributes
        )
        self.workflows_tbl.put_item(Item=item)

    def create_workflow(self, group, workflow, tasks=[], **attributes):
        workflow_item = self.dbu.format_item(
            Entities.GROUP, group, Entities.WORKFLOW, workflow, **attributes
        )
        self.workflows_tbl.put_item(Item=workflow_item)

        for task in tasks:
            workflow_task_item = self.dbu.format_item(
                Entities.TASK, task, Entities.WORKFLOW, workflow
            )
            self.workflows_tbl.put_item(Item=workflow_task_item)

    # Retrieve operations
    def get_item(self, pk_prefix, pk_value, sk_prefix, sk_value):
        pk = f"{pk_prefix}#{pk_value}"
        sk = f"{sk_prefix}#{sk_value}"
        response = self.workflows_tbl.get_item(Key={"pk": pk, "sk": sk})
        item = response.get("Item")
        if item:
            return self.dbu.strip_prefix(item)
        return None

    def find_all_tools(self, user_groups):
        response = self.workflows_tbl.scan(
            FilterExpression=Attr("pk").is_in(user_groups)
            & Attr("sk").begins_with("TOOL#")
        )
        return [self.dbu.strip_prefix(item) for item in response["Items"]]

    def find_all_tasks(self, user_groups):
        response = self.workflows_tbl.scan(
            FilterExpression=Attr("pk").is_in(user_groups)
            & Attr("sk").begins_with("TASK#")
        )
        return [self.dbu.strip_prefix(item) for item in response["Items"]]

    def find_all_agents(self, user_groups):
        response = self.workflows_tbl.scan(
            FilterExpression=Attr("pk").is_in(user_groups)
            & Attr("sk").begins_with("AGENT#")
        )
        return [self.dbu.strip_prefix(item) for item in response["Items"]]

    def find_all_workflows(self, user_groups):
        response = self.workflows_tbl.scan(
            FilterExpression=Attr("pk").is_in(user_groups)
            & Attr("sk").begins_with("WORKFLOW#")
        )
        return [self.dbu.strip_prefix(item) for item in response["Items"]]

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

    def update_task(self, group, task, context=[], agent=None, tools=[], **attributes):
        pk = f"GROUP#{group}"
        sk = f"TASK#{task}"

        # Update task item
        update_expression = "SET " + ", ".join(f"#{k}=:{k}" for k in attributes)
        expression_attribute_names = {f"#{k}": k for k in attributes}
        expression_attribute_values = {f":{k}": v for k, v in attributes.items()}
        self.workflows_tbl.update_item(
            Key={"pk": pk, "sk": sk},
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_attribute_names,
            ExpressionAttributeValues=expression_attribute_values,
        )

        # Update context, agent, and tool items
        self.workflows_tbl.delete_item(Key={"pk": pk, "sk": f"TASK#{task}"})
        for c in context:
            context_item = self.dbu.format_item(Entities.TASK, c, Entities.TASK, task)
            self.workflows_tbl.put_item(Item=context_item)

        if agent:
            agent_item = self.dbu.format_item(
                Entities.AGENT, agent, Entities.TASK, task
            )
            self.workflows_tbl.put_item(Item=agent_item)

        for tool in tools:
            tool_item = self.dbu.format_item(Entities.TOOL, tool, Entities.TASK, task)
            self.workflows_tbl.put_item(Item=tool_item)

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

    def update_workflow(self, group, workflow, tasks=[], **attributes):
        pk = f"GROUP#{group}"
        sk = f"WORKFLOW#{workflow}"

        # Update workflow item
        update_expression = "SET " + ", ".join(f"#{k}=:{k}" for k in attributes)
        expression_attribute_names = {f"#{k}": k for k in attributes}
        expression_attribute_values = {f":{k}": v for k, v in attributes.items()}
        self.workflows_tbl.update_item(
            Key={"pk": pk, "sk": sk},
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_attribute_names,
            ExpressionAttributeValues=expression_attribute_values,
        )

        # Update workflow tasks
        self.workflows_tbl.delete_item(Key={"pk": pk, "sk": f"WORKFLOW#{workflow}"})
        for task in tasks:
            workflow_task_item = self.dbu.format_item(
                Entities.TASK, task, Entities.WORKFLOW, workflow
            )
            self.workflows_tbl.put_item(Item=workflow_task_item)

    # Delete operations
    def delete_items(table, sk_prefix):
        response = table.scan(FilterExpression=Key("sk").begins_with(sk_prefix))
        items = response["Items"]
        with table.batch_writer() as batch:
            for item in items:
                batch.delete_item(Key={"pk": item["pk"], "sk": item["sk"]})

    def delete_tool(self, group, tool):
        pk = f"GROUP#{group}"
        sk_tool = f"TOOL#{tool}"

        response = self.workflows_tbl.scan(
            FilterExpression=Key("pk").eq(pk) & Key("sk").begins_with("TOOL#")
        )
        items = response["Items"]

        if not any(item["sk"] != sk_tool for item in items):
            AzureWorkflows.delete_items(self.workflows_tbl, sk_tool)

    def delete_task(self, group, task):
        pk = f"GROUP#{group}"
        sk_task = f"TASK#{task}"

        response = self.workflows_tbl.scan(
            FilterExpression=Key("pk").eq(pk) & Key("sk").begins_with("TASK#")
        )
        items = response["Items"]

        if not any(item["sk"] != sk_task for item in items):
            AzureWorkflows.delete_items(self.workflows_tbl, sk_task)

    def delete_agent(self, group, agent):
        pk = f"GROUP#{group}"
        sk_agent = f"AGENT#{agent}"

        response = self.workflows_tbl.scan(
            FilterExpression=Key("pk").eq(pk) & Key("sk").begins_with("AGENT#")
        )
        items = response["Items"]

        if not any(item["sk"] != sk_agent for item in items):
            AzureWorkflows.delete_items(self.workflows_tbl, sk_agent)

    def delete_workflow(self, group, workflow):
        sk_workflow = f"WORKFLOW#{workflow}"
        AzureWorkflows.delete_items(self.workflows_tbl, sk_workflow)
