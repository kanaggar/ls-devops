import datetime
import os
import json
import re
import uuid
from bson import Regex
from boto3.dynamodb.conditions import Key, Attr


class ToolsDbUpdate:

    def __init__(self, db_config, default_group):
        self.db_config = db_config.table
        self.default_group = default_group

    def find_json_files(self, directory):
        json_files = []
        for root, dirs, files in os.walk(directory):
            for file in files:
                if file.endswith(".json"):
                    json_files.append(os.path.join(root, file))
        return json_files

    def read_json_file(self, file_path):
        with open(file_path, "r") as f:
            data = json.load(f)
        return data

    def check_document_existence(self, name):
        response = self.db_config.scan(
            FilterExpression=Attr("sk").begins_with("TOOL#")
            & Attr("name").eq(name)
            & Attr("isDeleted").eq(False)
        )
        return response["Items"] != []

    def insert_document(self, data):
        tools_data = {
            "pk": f'GROUP#{self.default_group}',
            "sk": f"TOOL#{str(uuid.uuid4())}",
            "name": data.get("name"),
            "description": data.get("description"),
            "parameters": data.get("parameters"),
            "type": "custom",
            "location": "backend",
            "createdBy": data.get("createdBy"),
            "createdAt": datetime.datetime.utcnow().isoformat(),
            "updatedAt": datetime.datetime.utcnow().isoformat(),
            "isDeleted": False,
        }
        self.db_config.put_item(Item=tools_data)

    def main(self):
        script_directory = os.path.dirname(os.path.realpath(__file__))

        directory_to_search = os.path.abspath(os.path.join(script_directory, os.pardir))
        json_files = self.find_json_files(directory_to_search)

        for file_path in json_files:
            json_data = self.read_json_file(file_path)

            name = json_data.get("name", "")

            if not self.check_document_existence(name):

                self.insert_document(json_data)
            else:
                print(
                    f"Document with name {name} already exists in dynamoDB. Skipping insertion."
                )
