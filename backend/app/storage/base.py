from pathlib import Path
from typing import Protocol


class PrivateStorage(Protocol):
    def save(self, key: str, content: bytes) -> Path: ...

    def path_for(self, key: str) -> Path: ...

    def delete(self, key: str) -> None: ...
