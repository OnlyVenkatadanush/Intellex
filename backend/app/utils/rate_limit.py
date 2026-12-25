import socket
from urllib.parse import urlparse

from slowapi import Limiter
from slowapi.util import get_remote_address

from backend.app.config import settings


def _is_redis_reachable(redis_url: str) -> bool:
    parsed = urlparse(redis_url)
    host = parsed.hostname or "localhost"
    port = parsed.port or 6379
    try:
        with socket.create_connection((host, port), timeout=0.3):
            return True
    except OSError:
        return False


def _storage_uri() -> str:
    if settings.ENVIRONMENT.lower() == "test":
        return "memory://"
    if settings.REDIS_URL and _is_redis_reachable(settings.REDIS_URL):
        return settings.REDIS_URL
    return "memory://"


limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[f"{settings.RATE_LIMIT_PER_MINUTE}/minute"],
    storage_uri=_storage_uri(),
    swallow_errors=True,
)
