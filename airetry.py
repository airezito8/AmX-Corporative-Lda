"""airetry.py — Decorador de retry com backoff exponencial e jitter.

Uso:
    from airetry import retry

    @retry(max_attempts=3, base_delay=1.0, exceptions=(ConnectionError,))
    def fetch_data(url):
        return urllib.request.urlopen(url).read()

    # Ou com configuração explícita por chamada:
    from airetry import RetryPolicy
    policy = RetryPolicy(max_attempts=5, base_delay=0.5, max_delay=30.0)
    result = policy.call(some_func, arg1, arg2)

Características:
    - Backoff exponencial: delay = base_delay * 2 ** (attempt - 1)
    - Jitter full: aleatoriza entre 0 e 2 * delay (evita thundering herd)
    - Cap em max_delay (não espera mais do que isto)
    - Logger opcional (airlog) para cada tentativa
    - Não captura KeyboardInterrupt (cancelamento do utilizador passa sempre)
"""

from __future__ import annotations

import functools
import random
import time
from typing import Callable, Optional, Tuple, Type, TypeVar, Any

T = TypeVar("T")


class RetryExhausted(Exception):
    """Levantada quando todas as tentativas falharam."""

    def __init__(self, last_exception: BaseException, attempts: int):
        super().__init__(
            f"Falhou após {attempts} tentativa(s); último erro: {last_exception!r}"
        )
        self.last_exception = last_exception
        self.attempts = attempts


class RetryPolicy:
    """Política de retry reutilizável."""

    def __init__(
        self,
        max_attempts: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 30.0,
        exceptions: Tuple[Type[BaseException], ...] = (Exception,),
        jitter: bool = True,
        logger: Optional[Any] = None,
    ):
        if max_attempts < 1:
            raise ValueError("max_attempts deve ser >= 1")
        if base_delay < 0:
            raise ValueError("base_delay deve ser >= 0")
        if max_delay < base_delay:
            raise ValueError("max_delay deve ser >= base_delay")
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.exceptions = exceptions
        self.jitter = jitter
        self.logger = logger

    def _delay_for(self, attempt: int) -> float:
        """Calcula o delay antes da tentativa `attempt` (1-based)."""
        delay = self.base_delay * (2 ** (attempt - 1))
        delay = min(delay, self.max_delay)
        if self.jitter and delay > 0:
            # Jitter full: uniform entre 0 e 2*delay, centrado em delay
            delay = random.uniform(0, 2 * delay)
        return delay

    def call(self, func: Callable[..., T], *args, **kwargs) -> T:
        """Executa func(*args, **kwargs) com retry aplicado."""
        last_exc: Optional[BaseException] = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                return func(*args, **kwargs)
            except (KeyboardInterrupt, SystemExit):
                # Cancelamento/terminação do utilizador: nunca é retentado,
                # mesmo que `exceptions` inclua BaseException.
                raise
            except self.exceptions as exc:
                last_exc = exc
                if attempt >= self.max_attempts:
                    break
                delay = self._delay_for(attempt)
                if self.logger is not None:
                    try:
                        self.logger.warning(
                            "retry: %s falhou (tentativa %d/%d): %r; a aguardar %.2fs",
                            getattr(func, "__name__", "func"),
                            attempt,
                            self.max_attempts,
                            exc,
                            delay,
                        )
                    except Exception:
                        pass
                if delay > 0:
                    time.sleep(delay)
        assert last_exc is not None  # só se sai do loop via break, com excepção
        # `from` preserva a causa original na stack trace
        raise RetryExhausted(last_exc, self.max_attempts) from last_exc


def retry(
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    exceptions: Tuple[Type[BaseException], ...] = (Exception,),
    jitter: bool = True,
) -> Callable:
    """Decorador: aplica RetryPolicy à função decorada."""

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        policy = RetryPolicy(
            max_attempts=max_attempts,
            base_delay=base_delay,
            max_delay=max_delay,
            exceptions=exceptions,
            jitter=jitter,
        )

        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            return policy.call(func, *args, **kwargs)

        # Expor a política para introspecção / testes
        wrapper.retry_policy = policy  # type: ignore[attr-defined]
        return wrapper

    return decorator
