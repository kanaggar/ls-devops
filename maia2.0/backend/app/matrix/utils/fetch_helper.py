from typing import Optional
from utils.constant import Entities


def update_session_status(workflows_tbl, group, session, status, metadata=None, updatedBy=None):
    pk = f"GROUP#{group}"
    sk = f"SESSION#{session}"
    update_expression = "SET #status=:status, #metadata=:metadata, #updatedBy=:updatedBy"
    expression_attribute_names = {"#status": "status", "#metadata": "metadata", "#updatedBy":"updatedBy"}
    expression_attribute_values = {":status": status, ":metadata": metadata, ":updatedBy":updatedBy}

    workflows_tbl.update_item(
        Key={"pk": pk, "sk": sk},
        UpdateExpression=update_expression,
        ExpressionAttributeNames=expression_attribute_names,
        ExpressionAttributeValues=expression_attribute_values,
    )


async def fetch_item_details_by_pk(group, service, pk_prefix, pk_suffix, sk_prefix):
    pk = f"{pk_prefix}#{pk_suffix}"
    records_associated_with_pk = service.get_items_by_pk(pk, sk_prefix)
    additional_details = []

    for record in records_associated_with_pk:
        # check if sort key is CONTEXT and assign TASK to it as TASK is the one that is associated with GROUP
        if sk_prefix == Entities.CONTEXT:
            sk_prefix = Entities.TASK
        result = service.get_item(
            Entities.GROUP, group, sk_prefix, record.get("sk").split("#", 1)[1]
        )

        # check for tools property and fetch additional tools data
        if result and result.get("tools"):
            result["tools"] = await fetch_item_details_by_pk(
                group,
                service,
                sk_prefix,
                record.get("sk").split("#", 1)[1],
                Entities.TOOL,
            )

        # check for agent property and fetch agent details
        if result and result.get("agent"):
            agent_details = await fetch_item_details_by_pk(
                group,
                service,
                sk_prefix,
                record.get("sk").split("#", 1)[1],
                Entities.AGENT,
            )
            result["agent"] = agent_details[0]

        # check for tasks property and fetch task details
        if result and result.get("tasks"):
            result["tasks"] = await fetch_item_details_by_pk(
                group,
                service,
                sk_prefix,
                record.get("sk").split("#", 1)[1],
                Entities.TASK,
            )

        additional_details.append(result)

    return additional_details


async def fetch_item_details(service, pk_prefix, pk_suffix, sk_prefix, sk_suffix, default_group):

    result = service.get_item(pk_prefix, pk_suffix, sk_prefix, sk_suffix)

    if result:

        # check for tools property and fetch tools details
        if result.get("tools"):
            tools_details = []
            for tool in result.get("tools"):
                tool_details = await fetch_item_details(
                    service,
                    pk_prefix,
                    default_group,
                    Entities.TOOL,
                    tool.get("id"),
                    default_group
                )
                if tool_details:
                    tools_details.append(tool_details)
            result["tools"] = tools_details

        # check for agent property and fetch agent details
        agentId = result.get("agentId")
        if agentId:
            agent_details = await fetch_item_details(
                service,
                pk_prefix,
                pk_suffix,
                Entities.AGENT,
                agentId,
                default_group
            )
            result["agent"] = agent_details

        # check for tasks property and fetch task details
        if result.get("tasks"):
            tasks_details = []
            for task in result.get("tasks"):
                task_details = await fetch_item_details(
                    service,
                    pk_prefix,
                    pk_suffix,
                    Entities.TASK,
                    task.get("id"),
                    default_group
                )
                if task_details:
                    tasks_details.append(task_details)
            result["tasks"] = tasks_details
    return result
