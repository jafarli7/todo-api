import secrets

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

from src.config import get_api_keys

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def get_current_user(api_key: str | None = Security(api_key_header)) -> str:
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-API-Key header",
        )
    configured = get_api_keys()
    for valid_key, username in configured.items():
        if secrets.compare_digest(api_key, valid_key):
            return username
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid API key",
    )
