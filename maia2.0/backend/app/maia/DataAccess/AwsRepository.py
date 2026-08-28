import boto3

from BusinessLogic.Config import AwsDbConfig


class AwsRepository:
    def __init__(self, config: AwsDbConfig) -> None:
        self.database = boto3.resource(
            service_name=config.DB_SERVICE,
            endpoint_url=config.DB_ENDPOINT_URL,
            region_name=config.REGION
        )
        