import asyncio
import random
import time
from enum import Enum
from functools import wraps
from typing import Any, Callable, Tuple, Type

import structlog

logger = structlog.get_logger(__name__)


def retry_with_backoff(
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
    reraise: bool = True,
):
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_exc = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except exceptions as exc:
                    last_exc = exc
                    if attempt == max_attempts:
                        logger.error("retry_exhausted", func=func.__name__, attempts=max_attempts, error=str(exc))
                        if reraise:
                            raise
                        return None
                    delay = min(base_delay * (2 ** (attempt - 1)), max_delay)
                    sleep_time = delay + random.uniform(0, delay * 0.3)
                    logger.warning("retry_attempt", func=func.__name__, attempt=attempt, delay_s=round(sleep_time, 2))
                    await asyncio.sleep(sleep_time)
            if reraise and last_exc:
                raise last_exc
            return None

        return wrapper

    return decorator


class CircuitState(Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitOpenError(Exception):
    pass


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, recovery_timeout: float = 30.0, name: str = "default"):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.name = name
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time = 0.0

    @property
    def state(self) -> CircuitState:
        if self._state == CircuitState.OPEN:
            if time.monotonic() - self._last_failure_time >= self.recovery_timeout:
                self._state = CircuitState.HALF_OPEN
        return self._state

    def _record_success(self) -> None:
        self._failure_count = 0
        self._state = CircuitState.CLOSED

    def _record_failure(self, exc: Exception) -> None:
        self._failure_count += 1
        self._last_failure_time = time.monotonic()
        if self._failure_count >= self.failure_threshold:
            self._state = CircuitState.OPEN
            logger.error("circuit_opened", breaker=self.name, failures=self._failure_count, error=str(exc))

    async def call(self, func: Callable, *args, **kwargs) -> Any:
        if self.state == CircuitState.OPEN:
            raise CircuitOpenError(f"Circuit breaker '{self.name}' is OPEN.")
        try:
            result = await func(*args, **kwargs)
            self._record_success()
            return result
        except Exception as exc:
            self._record_failure(exc)
            raise


async def with_timeout(coro, timeout_seconds: float, fallback=None):
    try:
        return await asyncio.wait_for(coro, timeout=timeout_seconds)
    except asyncio.TimeoutError:
        logger.warning("operation_timeout", timeout_s=timeout_seconds)
        return fallback


gemini_breaker = CircuitBreaker(failure_threshold=7, recovery_timeout=15.0, name="gemini-api")
groq_breaker = CircuitBreaker(failure_threshold=5, recovery_timeout=15.0, name="groq-api")
arxiv_breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=30.0, name="arxiv-api")
pubmed_breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=30.0, name="pubmed-api")
crossref_breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=30.0, name="crossref-api")
semantic_scholar_breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=45.0, name="semantic-scholar-api")
openalex_breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=30.0, name="openalex-api")
tavily_breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=30.0, name="tavily-api")
