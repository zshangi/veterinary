from functools import lru_cache

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.storage.local import LocalPrivateStorage


@lru_cache
def get_private_storage_for_path(path: str) -> LocalPrivateStorage:
    return LocalPrivateStorage(path)


def get_private_storage(settings: Settings = Depends(get_settings)) -> LocalPrivateStorage:
    return get_private_storage_for_path(settings.private_upload_dir)
