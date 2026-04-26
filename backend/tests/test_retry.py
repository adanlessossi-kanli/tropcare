"""Unit tests for the retry utility (Task 18.1).

Validates exponential backoff behaviour, ServiceUnavailableError after
exhausted retries, and correct handling of both sync and async callables.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.utils.retry import (
    ServiceUnavailableError,
    retry_async,
    retry_sync,
    with_retry,
)


# ---------------------------------------------------------------------------
# retry_async
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_retry_async_succeeds_first_try():
    fn = AsyncMock(return_value="ok")
    result = await retry_async(fn, service_name="db")
    assert result == "ok"
    assert fn.await_count == 1


@pytest.mark.asyncio
async def test_retry_async_succeeds_after_transient_failure():
    fn = AsyncMock(side_effect=[ConnectionError("down"), "ok"])
    with patch("app.utils.retry.asyncio.sleep", new_callable=AsyncMock):
        result = await retry_async(fn, service_name="db", base_delay=0.01)
    assert result == "ok"
    assert fn.await_count == 2


@pytest.mark.asyncio
async def test_retry_async_raises_after_all_retries_exhausted():
    fn = AsyncMock(side_effect=ConnectionError("down"))
    with patch("app.utils.retry.asyncio.sleep", new_callable=AsyncMock):
        with pytest.raises(ServiceUnavailableError) as exc_info:
            await retry_async(fn, service_name="llm", max_retries=3, base_delay=0.01)
    assert exc_info.value.service == "llm"
    assert exc_info.value.attempts == 3
    assert isinstance(exc_info.value.last_error, ConnectionError)
    assert fn.await_count == 3


@pytest.mark.asyncio
async def test_retry_async_does_not_catch_non_retryable():
    fn = AsyncMock(side_effect=ValueError("bad input"))
    with pytest.raises(ValueError, match="bad input"):
        await retry_async(fn, service_name="db", base_delay=0.01)
    assert fn.await_count == 1


@pytest.mark.asyncio
async def test_retry_async_exponential_delays():
    fn = AsyncMock(side_effect=[TimeoutError(), TimeoutError(), "ok"])
    delays: list[float] = []

    async def capture_delay(d: float) -> None:
        delays.append(d)

    with patch("app.utils.retry.asyncio.sleep", side_effect=capture_delay):
        await retry_async(fn, service_name="os", base_delay=0.5, backoff_factor=2.0)

    assert delays == pytest.approx([0.5, 1.0])


# ---------------------------------------------------------------------------
# retry_sync
# ---------------------------------------------------------------------------


def test_retry_sync_succeeds_first_try():
    fn = MagicMock(return_value="ok")
    result = retry_sync(fn, service_name="db")
    assert result == "ok"
    assert fn.call_count == 1


def test_retry_sync_succeeds_after_transient_failure():
    fn = MagicMock(side_effect=[OSError("fail"), "ok"])
    with patch("app.utils.retry.time.sleep"):
        result = retry_sync(fn, service_name="opensearch", base_delay=0.01)
    assert result == "ok"
    assert fn.call_count == 2


def test_retry_sync_raises_after_all_retries_exhausted():
    fn = MagicMock(side_effect=TimeoutError("timeout"))
    with patch("app.utils.retry.time.sleep"):
        with pytest.raises(ServiceUnavailableError) as exc_info:
            retry_sync(fn, service_name="db", max_retries=3, base_delay=0.01)
    assert exc_info.value.service == "db"
    assert exc_info.value.attempts == 3
    assert fn.call_count == 3


# ---------------------------------------------------------------------------
# with_retry decorator
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_with_retry_decorator_async():
    call_count = 0

    @with_retry(service_name="llm", max_retries=3, base_delay=0.01)
    async def flaky_call() -> str:
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise ConnectionError("down")
        return "success"

    with patch("app.utils.retry.asyncio.sleep", new_callable=AsyncMock):
        result = await flaky_call()
    assert result == "success"
    assert call_count == 3


def test_with_retry_decorator_sync():
    call_count = 0

    @with_retry(service_name="opensearch", max_retries=2, base_delay=0.01)
    def flaky_call() -> str:
        nonlocal call_count
        call_count += 1
        if call_count < 2:
            raise BrokenPipeError("broken")
        return "done"

    with patch("app.utils.retry.time.sleep"):
        result = flaky_call()
    assert result == "done"
    assert call_count == 2


def test_with_retry_decorator_preserves_function_name():
    @with_retry(service_name="db")
    async def my_async_fn() -> None:
        pass

    @with_retry(service_name="db")
    def my_sync_fn() -> None:
        pass

    assert my_async_fn.__name__ == "my_async_fn"
    assert my_sync_fn.__name__ == "my_sync_fn"


# ---------------------------------------------------------------------------
# ServiceUnavailableError
# ---------------------------------------------------------------------------


def test_service_unavailable_error_message():
    err = ServiceUnavailableError("database", 3, ConnectionError("refused"))
    assert "database" in str(err)
    assert "3" in str(err)
    assert "refused" in str(err)
