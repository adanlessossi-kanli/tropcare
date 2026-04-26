"""Retry utility with exponential backoff for transient failures.

Provides a generic retry mechanism for calls to the database, LLM service,
and OpenSearch.  Signals unavailability only after all retries are exhausted.

Exigence : 12.5
"""

from __future__ import annotations

import asyncio
import functools
import logging
import time
from collections.abc import Callable
from typing import Any, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")

# Transient exceptions that warrant a retry
TRANSIENT_EXCEPTIONS: tuple[type[BaseException], ...] = (
    ConnectionError,
    TimeoutError,
    OSError,
    ConnectionRefusedError,
    ConnectionResetError,
    BrokenPipeError,
)


class ServiceUnavailableError(Exception):
    """Raised when a service remains unavailable after all retry attempts."""

    def __init__(self, service: str, attempts: int, last_error: BaseException) -> None:
        self.service = service
        self.attempts = attempts
        self.last_error = last_error
        super().__init__(
            f"Service '{service}' indisponible après {attempts} tentatives : {last_error}"
        )


async def retry_async(
    fn: Callable[..., Any],
    *args: Any,
    service_name: str = "unknown",
    max_retries: int = 3,
    base_delay: float = 0.5,
    backoff_factor: float = 2.0,
    retryable_exceptions: tuple[type[BaseException], ...] = TRANSIENT_EXCEPTIONS,
    **kwargs: Any,
) -> Any:
    """Call *fn* with retry and exponential backoff.

    Parameters
    ----------
    fn:
        An async callable to invoke.
    service_name:
        Human-readable name used in log messages and the final error.
    max_retries:
        Maximum number of attempts (default 3).
    base_delay:
        Initial delay in seconds before the first retry (default 0.5).
    backoff_factor:
        Multiplier applied to the delay after each attempt (default 2).
    retryable_exceptions:
        Tuple of exception types that trigger a retry.
    """
    last_error: BaseException | None = None

    for attempt in range(1, max_retries + 1):
        try:
            return await fn(*args, **kwargs)
        except retryable_exceptions as exc:
            last_error = exc
            if attempt < max_retries:
                delay = base_delay * (backoff_factor ** (attempt - 1))
                logger.warning(
                    "%s — tentative %d/%d échouée (%s). Retry dans %.2fs",
                    service_name,
                    attempt,
                    max_retries,
                    exc,
                    delay,
                )
                await asyncio.sleep(delay)
            else:
                logger.error(
                    "%s — tentative %d/%d échouée (%s). Aucune tentative restante.",
                    service_name,
                    attempt,
                    max_retries,
                    exc,
                )

    raise ServiceUnavailableError(service_name, max_retries, last_error)  # type: ignore[arg-type]


def retry_sync(
    fn: Callable[..., Any],
    *args: Any,
    service_name: str = "unknown",
    max_retries: int = 3,
    base_delay: float = 0.5,
    backoff_factor: float = 2.0,
    retryable_exceptions: tuple[type[BaseException], ...] = TRANSIENT_EXCEPTIONS,
    **kwargs: Any,
) -> Any:
    """Synchronous variant of :func:`retry_async`."""
    last_error: BaseException | None = None

    for attempt in range(1, max_retries + 1):
        try:
            return fn(*args, **kwargs)
        except retryable_exceptions as exc:
            last_error = exc
            if attempt < max_retries:
                delay = base_delay * (backoff_factor ** (attempt - 1))
                logger.warning(
                    "%s — tentative %d/%d échouée (%s). Retry dans %.2fs",
                    service_name,
                    attempt,
                    max_retries,
                    exc,
                    delay,
                )
                time.sleep(delay)
            else:
                logger.error(
                    "%s — tentative %d/%d échouée (%s). Aucune tentative restante.",
                    service_name,
                    attempt,
                    max_retries,
                    exc,
                )

    raise ServiceUnavailableError(service_name, max_retries, last_error)  # type: ignore[arg-type]


def with_retry(
    service_name: str = "unknown",
    max_retries: int = 3,
    base_delay: float = 0.5,
    backoff_factor: float = 2.0,
    retryable_exceptions: tuple[type[BaseException], ...] = TRANSIENT_EXCEPTIONS,
) -> Callable:
    """Decorator that adds retry with exponential backoff.

    Works on both sync and async callables.

    Usage::

        @with_retry(service_name="database", max_retries=3)
        async def fetch_patient(patient_id: str) -> dict: ...

        @with_retry(service_name="opensearch")
        def search_index(query: str) -> list: ...
    """

    def decorator(fn: Callable) -> Callable:
        if asyncio.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                return await retry_async(
                    fn,
                    *args,
                    service_name=service_name,
                    max_retries=max_retries,
                    base_delay=base_delay,
                    backoff_factor=backoff_factor,
                    retryable_exceptions=retryable_exceptions,
                    **kwargs,
                )
            return async_wrapper
        else:
            @functools.wraps(fn)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                return retry_sync(
                    fn,
                    *args,
                    service_name=service_name,
                    max_retries=max_retries,
                    base_delay=base_delay,
                    backoff_factor=backoff_factor,
                    retryable_exceptions=retryable_exceptions,
                    **kwargs,
                )
            return sync_wrapper

    return decorator
