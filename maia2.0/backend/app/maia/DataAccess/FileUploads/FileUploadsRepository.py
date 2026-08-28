from __future__ import annotations
from typing import Protocol


class FileUploadsFactory:
    def create(filtered_file_uploads: list):
        file_uploads = []

        for file_upload in filtered_file_uploads:
            if "category" not in file_upload.keys():
                continue

            if file_upload["category"] == "in-session":
                file_uploads.append(InMemoryFileUploads(file_upload))
            elif file_upload["category"] == "knowledgebase":
                file_uploads.append(KBFileUploads(file_upload))
        return file_uploads


class FileUploads(Protocol):
    id: str
    fileName: list[str]
    department: str
    group: list[str]
    status: str
    category: str

    def __init__(self, item) -> None:
        self.id = item.get("id", None)
        self.fileName = item["fileName"]
        self.status = item["status"]
        self.department = item["dpt"]
        self.group = item["grp"]
        self.category = item["category"]


class InMemoryFileUploads(FileUploads):
    def __init__(self, item):
        super().__init__(item)


class KBFileUploads(FileUploads):
    def __init__(self, item: str):
        super().__init__(item)
