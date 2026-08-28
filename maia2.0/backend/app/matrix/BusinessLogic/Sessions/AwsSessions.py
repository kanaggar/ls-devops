import uuid
from boto3.dynamodb.conditions import Key, Attr
from datetime import datetime, timedelta
from db.utils import DBUtils
from utils.constant import Entities, S3WorkflowSessionRootFolder


class AwsSessions:

    def __init__(self, session_tbl, config) -> None:
        self.db_config = session_tbl
        self.session_tbl = self.db_config.table
        self.config = config
        self.dbu = DBUtils()

    def create_session(self, group, **attributes):
        id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        userId = attributes.get("userId")
        additional_details = {
            "createdAt": now,
            "updatedAt": now,
            "isDeleted": False,
            "sessionMetadata": {},
            "status": "",
            "error": "",
            "s3Path": f"{S3WorkflowSessionRootFolder.WORKFLOW_SESSIONS_PATH}/{group}/{userId}/{id}",
        }
        attributes.update(additional_details)
        item = self.dbu.format_item(
            Entities.GROUP, group, Entities.SESSION, id, **attributes
        )
        self.session_tbl.put_item(Item=item)
        return id

    def update_session(self, group, session, **attributes):
        pk = f"GROUP#{group}"
        sk = f"SESSION#{session}"
        update_expression = "SET " + ", ".join(f"#{k}=:{k}" for k in attributes)
        expression_attribute_names = {f"#{k}": k for k in attributes}
        expression_attribute_values = {f":{k}": v for k, v in attributes.items()}
        self.session_tbl.update_item(
            Key={"pk": pk, "sk": sk},
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_attribute_names,
            ExpressionAttributeValues=expression_attribute_values,
        )
        return session

    # Retrieve operations
    def get_session_by_id(self, pk_prefix, pk_value, sk_prefix, sk_value):
        pk = f"{pk_prefix}#{pk_value}"
        sk = f"{sk_prefix}#{sk_value}"
        response = self.session_tbl.get_item(Key={"pk": pk, "sk": sk})
        item = response.get("Item")
        if item:
            return self.dbu.strip_prefix(item)
        return None

    def find_all_sessions(self, user_groups, sk_prefix):
        formatted_user_groups = self.dbu.format_user_groups(user_groups)
        result = []
        for group in formatted_user_groups:
            response = self.session_tbl.query(
                KeyConditionExpression=Key("pk").eq(group)
                & Key("sk").begins_with(sk_prefix)
            )
            result.extend(self.dbu.strip_prefix(item) for item in response["Items"])

        return result

    def delete_session(self, group, session):
        pk = f"GROUP#{group}"
        sk = f"SESSION#{session}"
        self.session_tbl.delete_item(Key={"pk": pk, "sk": sk})
        return True

    def delete_sessions_by_ttl(self, ttl_days):
        cutoff_date = datetime.now() - timedelta(days=ttl_days)
        response = self.sessions_tbl.scan(
            FilterExpression=Attr("created_ts").lt(
                cutoff_date.strftime("%Y-%m-%dT%H:%M:%SZ")
            )
        )
        for item in response["Items"]:
            pk = item["pk"]
            sk = item["sk"]
            self.sessions_tbl.delete_item(Key={"pk": pk, "sk": sk})
