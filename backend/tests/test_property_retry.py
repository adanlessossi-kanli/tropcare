"""Property-based tests for the retry utility (Task 18.4.1).

Uses Hypothesis to verify retry properties hold for all generated inputs.

**Validates: Requirements 12.5**
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st

from app.utils.retry import (
    ServiceUnavailableError,
    retry_async,
    with_retry,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _run_async(coro):
    """Run an async coroutine in a new event loop."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Hypothesis strategies
# ---------------------------------------------------------------------------

max_retries_st = st.integers(min_value=1, max_value=5)
base_delay_st = st.floats(min_value=0.01, max_value=2.0, allow_nan=False, allow_infinity=False)
backoff_factor_st = st.floats(min_value=1.0, max_value=4.0, allow_nan=False, allow_infinity=False)
service_name_st = st.sampled_from(["db", "llm", "opensearch", "s3", "api"])
return_value_st = st.one_of(
    st.text(min_size=1, max_size=20),
    st.integers(min_value=0, max_value=1000),
    st.lists(st.integers(), min_size=0, max_size=5),
)


# ---------------------------------------------------------------------------
# Property 38.1: Retry succeeds if any attempt succeeds
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    max_retries=max_retries_st,
    num_failures=st.data(),
    return_value=return_value_st,
    service_name=service_name_st,
)
def test_property_38_retry_succeeds_if_any_attempt_succeeds(
    max_retries, num_failures, return_value, service_name
):
    """Feature: tropcare, Property 38: Retry with exponential backoff

    **Validates: Requirements 12.5**

    For any number of initial failures (0 to max_retries-1) followed by a
    success, retry_async returns the successful result.
    """
    failures_before_success = num_failures.draw(
        st.integers(min_value=0, max_value=max_retries - 1)
    )

    async def _run():
        side_effects: list = [
            ConnectionError("transient") for _ in range(failures_before_success)
        ]
        side_effects.append(return_value)

        fn = AsyncMock(side_effect=side_effects)

        with patch("app.utils.retry.asyncio.sleep", new_callable=AsyncMock):
            result = await retry_async(
                fn,
                service_name=service_name,
                max_retries=max_retries,
                base_delay=0.01,
            )

        assert result == return_value, (
            f"Expected {return_value!r} after {failures_before_success} failures, got {result!r}"
        )
        assert fn.await_count == failures_before_success + 1, (
            f"Expected {failures_before_success + 1} calls, got {fn.await_count}"
        )

    _run_async(_run())


# ---------------------------------------------------------------------------
# Property 38.2: ServiceUnavailableError after exhausted retries
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    max_retries=max_retries_st,
    service_name=service_name_st,
)
def test_property_38_service_unavailable_after_exhausted_retries(
    max_retries, service_name
):
    """Feature: tropcare, Property 38: Retry with exponential backoff

    **Validates: Requirements 12.5**

    For any max_retries value (1-5), if all attempts fail with a transient
    exception, ServiceUnavailableError is raised with correct service name
    and attempt count.
    """
    async def _run():
        fn = AsyncMock(side_effect=ConnectionError("down"))

        with patch("app.utils.retry.asyncio.sleep", new_callable=AsyncMock):
            try:
                await retry_async(
                    fn,
                    service_name=service_name,
                    max_retries=max_retries,
                    base_delay=0.01,
                )
                assert False, "Should have raised ServiceUnavailableError"
            except ServiceUnavailableError as exc:
                assert exc.service == service_name, (
                    f"Expected service '{service_name}', got '{exc.service}'"
                )
                assert exc.attempts == max_retries, (
                    f"Expected {max_retries} attempts, got {exc.attempts}"
                )
                assert isinstance(exc.last_error, ConnectionError), (
                    f"Expected ConnectionError, got {type(exc.last_error)}"
                )

        assert fn.await_count == max_retries, (
            f"Expected {max_retries} calls, got {fn.await_count}"
        )

    _run_async(_run())


# ---------------------------------------------------------------------------
# Property 38.3: Exponential backoff delays
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    max_retries=st.integers(min_value=2, max_value=5),
    base_delay=base_delay_st,
    backoff_factor=backoff_factor_st,
)
def test_property_38_exponential_backoff_delays(
    max_retries, base_delay, backoff_factor
):
    """Feature: tropcare, Property 38: Retry with exponential backoff

    **Validates: Requirements 12.5**

    For any base_delay and backoff_factor, the delays between retries follow
    the formula: delay_i = base_delay * (backoff_factor ^ (i-1)) for attempt i.
    """
    async def _run():
        # All attempts fail so we get max_retries - 1 sleep calls
        fn = AsyncMock(side_effect=ConnectionError("down"))
        delays: list[float] = []

        async def capture_delay(d: float) -> None:
            delays.append(d)

        with patch("app.utils.retry.asyncio.sleep", side_effect=capture_delay):
            try:
                await retry_async(
                    fn,
                    service_name="test",
                    max_retries=max_retries,
                    base_delay=base_delay,
                    backoff_factor=backoff_factor,
                )
            except ServiceUnavailableError:
                pass

        # There should be (max_retries - 1) delays (sleep happens between retries)
        assert len(delays) == max_retries - 1, (
            f"Expected {max_retries - 1} delays, got {len(delays)}"
        )

        for i, actual_delay in enumerate(delays):
            expected_delay = base_delay * (backoff_factor ** i)
            assert abs(actual_delay - expected_delay) < 1e-9, (
                f"Delay {i}: expected {expected_delay}, got {actual_delay}"
            )

    _run_async(_run())


# ---------------------------------------------------------------------------
# Property 38.4: Non-retryable exceptions propagate immediately
# ---------------------------------------------------------------------------


non_retryable_exception_st = st.sampled_from([
    ValueError("bad input"),
    TypeError("wrong type"),
    KeyError("missing"),
    RuntimeError("runtime failure"),
    AttributeError("no attr"),
])


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    exception=non_retryable_exception_st,
    max_retries=max_retries_st,
    service_name=service_name_st,
)
def test_property_38_non_retryable_exceptions_propagate_immediately(
    exception, max_retries, service_name
):
    """Feature: tropcare, Property 38: Retry with exponential backoff

    **Validates: Requirements 12.5**

    For any non-retryable exception, the function is called exactly once
    and the exception propagates without retry.
    """
    async def _run():
        fn = AsyncMock(side_effect=exception)

        try:
            await retry_async(
                fn,
                service_name=service_name,
                max_retries=max_retries,
                base_delay=0.01,
            )
            assert False, f"Should have raised {type(exception).__name__}"
        except type(exception):
            pass  # Expected — the exact exception type propagates

        assert fn.await_count == 1, (
            f"Non-retryable exception should cause exactly 1 call, got {fn.await_count}"
        )

    _run_async(_run())


# ---------------------------------------------------------------------------
# Property 38.5: with_retry decorator preserves function behavior
# ---------------------------------------------------------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    return_value=return_value_st,
    service_name=service_name_st,
)
def test_property_38_with_retry_preserves_function_behavior(
    return_value, service_name
):
    """Feature: tropcare, Property 38: Retry with exponential backoff

    **Validates: Requirements 12.5**

    For any successful function, the decorated version returns the same result.
    """
    async def _run():
        @with_retry(service_name=service_name, base_delay=0.01)
        async def successful_fn():
            return return_value

        result = await successful_fn()
        assert result == return_value, (
            f"Decorated function should return {return_value!r}, got {result!r}"
        )

    _run_async(_run())
