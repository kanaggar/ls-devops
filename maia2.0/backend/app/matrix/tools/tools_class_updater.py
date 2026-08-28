import os
import ast
import json


class ToolClassMapper:
    def __init__(self):
        self.directory_to_search = ""

    def find_json_files(self, directory):
        """Find all JSON files in the given directory and its subdirectories."""
        json_files = []
        for root, dirs, files in os.walk(directory):
            for file in files:
                if file.endswith(".json"):
                    json_files.append(os.path.join(root, file))
        return json_files

    def read_json_file(self, file_path):
        """Read and return the data from a JSON file."""
        with open(file_path, "r") as f:
            data = json.load(f)
        return data

    def extract_class_names_from_json(self, directory):
        """Extract class names from JSON files in the given directory and its subdirectories."""
        json_files = self.find_json_files(directory)
        class_names_from_json = set()
        for json_file in json_files:
            data = self.read_json_file(json_file)
            if "name" in data:
                class_names_from_json.add(data["name"])
        return class_names_from_json

    def find_python_classes(self, directory, class_names_from_json):
        """Find all Python class files in the subdirectories of the given directory and generate import statements for specified class names."""
        python_classes = []
        for root, dirs, files in os.walk(directory):
            if root == directory:
                continue
            for file in files:
                if file.endswith(".py"):
                    file_path = os.path.join(root, file)
                    try:
                        tree = ast.parse(open(file_path, "r").read())
                        for node in ast.walk(tree):
                            if (
                                isinstance(node, ast.ClassDef)
                                and node.name in class_names_from_json
                            ):
                                import_statement = f"from   tools.{os.path.relpath(root, directory)}.{file[:-3]} import {node.name}\n"
                                python_classes.append(import_statement)
                    except SyntaxError:
                        print(f"Syntax error in {file_path}, skipping.")
        return python_classes

    def write_imports_to_file(self, imports, output_file):
        with open(output_file, "w") as f:
            for import_statement in imports:
                f.write(import_statement)

            f.write("\ntool_class_mapping = {\n")
            for import_statement in imports:
                class_name = import_statement.split("import ")[1].split("\n")[0]
                f.write(f"    '{class_name}': {class_name},\n")
            f.write("}\n")

    def main(self):
        script_directory = os.path.dirname(os.path.realpath(__file__))
        self.directory_to_search = (
            os.path.abspath(os.path.join(script_directory, os.pardir)) + "/tools"
        )
        class_names_from_json = self.extract_class_names_from_json(
            self.directory_to_search
        )
        python_classes = self.find_python_classes(
            self.directory_to_search, class_names_from_json
        )
        output_file = os.path.join(self.directory_to_search, "tool_imports.py")
        self.write_imports_to_file(python_classes, output_file)
