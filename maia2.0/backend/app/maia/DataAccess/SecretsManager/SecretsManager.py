from typing import Protocol


class SecretsManager(Protocol):
    def get_secret(self, secret_id: str) -> str:
        ...
