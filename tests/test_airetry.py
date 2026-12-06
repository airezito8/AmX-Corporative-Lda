"""Testes para airetry.py."""

from __future__ import annotations

import time

import pytest

from airetry import RetryExhausted, RetryPolicy, retry


# ── RetryPolicy directa ────────────────────────────────────────────────


def test_returns_value_on_success():
    p = RetryPolicy(max_attempts=3)
    assert p.call(lambda: 42) == 42


def test_retries_until_success():
    counter = {"n": 0}

    def flaky():
        counter["n"] += 1
        if counter["n"] < 3:
            raise ConnectionError("fail")
        return "ok"

    p = RetryPolicy(max_attempts=5, base_delay=0.0, exceptions=(ConnectionError,))
    assert p.call(flaky) == "ok"
    assert counter["n"] == 3


def test_raises_retryexhausted_when_all_fail():
    p = RetryPolicy(max_attempts=2, base_delay=0.0, exceptions=(ValueError,))
    with pytest.raises(RetryExhausted) as exc_info:
        p.call(lambda: (_ for _ in ()).throw(ValueError("always")))
    assert exc_info.value.attempts == 2
    assert isinstance(exc_info.value.last_exception, ValueError)


def test_does_not_catch_other_exceptions():
    p = RetryPolicy(max_attempts=5, base_delay=0.0, exceptions=(ValueError,))
    with pytest.raises(KeyError):
        p.call(lambda: (_ for _ in ()).throw(KeyError("nope")))


def test_keyboard_interrupt_passes_through():
    p = RetryPolicy(max_attempts=5, base_delay=0.0)
    with pytest.raises(KeyboardInterrupt):
        p.call(lambda: (_ for _ in ()).throw(KeyboardInterrupt()))


def test_max_attempts_must_be_positive():
    with pytest.raises(ValueError):
        RetryPolicy(max_attempts=0)


def test_base_delay_must_be_non_negative():
    with pytest.raises(ValueError):
        RetryPolicy(max_attempts=1, base_delay=-1.0)


def test_max_delay_must_be_greater_equal_base_delay():
    with pytest.raises(ValueError):
        RetryPolicy(max_attempts=1, base_delay=2.0, max_delay=1.0)


def test_jitter_makes_delay_random():
    p = RetryPolicy(max_attempts=5, base_delay=1.0, max_delay=10.0, jitter=True)
    delays = [p._delay_for(2) for _ in range(20)]
    # Com jitter, base=1, attempt=2 → cap=2; uniform(0, 4) → ~[0, 4]
    assert all(0 <= d <= 4 for d in delays)
    # Variabilidade: nem todos iguais
    assert len(set(delays)) > 1


def test_no_jitter_is_deterministic():
    p = RetryPolicy(max_attempts=5, base_delay=1.0, max_delay=100.0, jitter=False)
    assert p._delay_for(1) == 1.0
    assert p._delay_for(2) == 2.0
    assert p._delay_for(3) == 4.0
    assert p._delay_for(4) == 8.0


def test_delay_capped_at_max_delay():
    p = RetryPolicy(max_attempts=10, base_delay=1.0, max_delay=5.0, jitter=False)
    assert p._delay_for(10) == 5.0


def test_logger_called_on_retry():
    log = []

    class FakeLogger:
        def warning(self, msg, *args):
            log.append((msg, args))

    p = RetryPolicy(
        max_attempts=3,
        base_delay=0.0,
        exceptions=(ConnectionError,),
        logger=FakeLogger(),
    )
    with pytest.raises(RetryExhausted):
        p.call(lambda: (_ for _ in ()).throw(ConnectionError("x")))
    # 2 tentativas falhadas (a 3ª não regista porque é a última)
    assert len(log) == 2


# ── Decorador @retry ───────────────────────────────────────────────────


def test_decorator_returns_value():
    @retry(max_attempts=3, base_delay=0.0)
    def add(a, b):
        return a + b

    assert add(2, 3) == 5


def test_decorator_retries_until_success():
    counter = {"n": 0}

    @retry(max_attempts=5, base_delay=0.0, exceptions=(RuntimeError,))
    def flaky():
        counter["n"] += 1
        if counter["n"] < 2:
            raise RuntimeError("once")
        return "done"

    assert flaky() == "done"
    assert counter["n"] == 2


def test_decorator_preserves_metadata():
    @retry(max_attempts=3, base_delay=0.0)
    def my_func(x):
        """Faz algo."""
        return x * 2

    assert my_func.__name__ == "my_func"
    assert my_func.__doc__ == "Faz algo."
    assert hasattr(my_func, "retry_policy")
    assert my_func.retry_policy.max_attempts == 3


def test_delay_actually_happens():
    """Com base_delay>0 e jitter=True, deve haver pausa real."""
    p = RetryPolicy(
        max_attempts=2,
        base_delay=0.05,
        max_delay=0.1,
        exceptions=(ConnectionError,),
        jitter=False,
    )
    start = time.monotonic()
    with pytest.raises(RetryExhausted):
        p.call(lambda: (_ for _ in ()).throw(ConnectionError("x")))
    elapsed = time.monotonic() - start
    # Pelo menos uma espera de ~0.05s
    assert elapsed >= 0.04
