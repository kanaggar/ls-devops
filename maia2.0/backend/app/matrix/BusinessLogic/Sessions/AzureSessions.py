from boto3.dynamodb.conditions import Key, Attr
from datetime import datetime, timedelta
from db.utils import DBUtils
from utils.constant import Entities


class AzureSessions:
    def __init__(self, session_tbl) -> None:
        self.db_config = session_tbl
        self.sessions_tbl = self.db_config.sessions_tbl
        self.dbu = DBUtils()

    def create_session(self, group, session, workflow, created_ts, **attributes):
        item = self.dbu.format_item(
            Entities.GROUP,
            group,
            Entities.SESSION,
            session,
            workflow=workflow,
            created_ts=created_ts,
            **attributes,
        )
        self.sessions_tbl.put_item(Item=item)

    def update_session(self, group, session, **attributes):
        pk = f"GROUP#{group}"
        sk = f"SESSION#{session}"
        update_expression = "SET " + ", ".join(f"#{k}=:{k}" for k in attributes)
        expression_attribute_names = {f"#{k}": k for k in attributes}
        expression_attribute_values = {f":{k}": v for k, v in attributes.items()}
        self.sessions_tbl.update_item(
            Key={"pk": pk, "sk": sk},
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_attribute_names,
            ExpressionAttributeValues=expression_attribute_values,
        )

    def delete_session(self, group, session):
        pk = f"GROUP#{group}"
        sk = f"SESSION#{session}"
        self.sessions_tbl.delete_item(Key={"pk": pk, "sk": sk})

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
