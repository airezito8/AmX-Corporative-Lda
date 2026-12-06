"""airlog.py — Logging estruturado para a AmX Corporative Lda.

Fornece:
- Um logger de raiz com RotatingFileHandler (logs/osinit.log)
- Saída também para stderr em modo consola (quando stdout ≠ None)
- Função get_logger(name) que devolve sempre o mesmo logger
- Níveis por módulo: defina AIRLOG_LEVEL=DEBUG para verbosidade máxima

Os ficheiros em logs/ são ignorados pelo git (.gitignore já tem essa regra).
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys
from datetime import datetime
from typing import Optional, Union


_DEFAULT_FMT = "%(asctime)s | %(levelname)-7s | %(name)-20s | %(message)s"
_DATEFMT = "%Y-%m-%d %H:%M:%S"


def _resolve_log_dir() -> str:
    """Resolve o directório de logs:

    - Se AIRLOG_DIR estiver definido no ambiente, usa-o (útil para testes).
    - Em modo frozen (PyInstaller exe): %APPDATA%/AMX-CORPORATIVE/logs
    - Caso contrário: directório do módulo airlog.py (ao lado do código).
    """
    env_dir = os.environ.get("AIRLOG_DIR")
    if env_dir:
        d = env_dir
    elif getattr(sys, "frozen", False):
        appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
        d = os.path.join(appdata, "AMX-CORPORATIVE", "logs")
    else:
        try:
            here = os.path.dirname(os.path.abspath(__file__))
        except NameError:
            here = os.getcwd()
        d = os.path.join(here, "logs")
    os.makedirs(d, exist_ok=True)
    return d


_initialised = False
_handlers: list[logging.Handler] = []


def setup_logging(
    level: Optional[Union[str, int]] = None,
    log_to_stderr: bool = True,
    max_bytes: int = 5 * 1024 * 1024,
    backup_count: int = 5,
) -> logging.Logger:
    """Inicializa o logger de raiz uma única vez.

    Usa o logger root do Python (`logging.getLogger()` sem nome) para que
    todos os loggers criados via `get_logger(__name__)` herdem automaticamente
    os handlers de ficheiro/stderr.

    Args:
        level: Nível ("DEBUG", "INFO", ...). Default INFO, ou env AIRLOG_LEVEL.
        log_to_stderr: Se True, envia também para stderr.
        max_bytes: Tamanho máximo do ficheiro antes de rotação (default 5 MB).
        backup_count: Nº de ficheiros de backup mantidos (default 5).
    """
    global _initialised
    if _initialised:
        return logging.getLogger()

    if isinstance(level, int):
        numeric_level = level
        level_name = logging.getLevelName(level)
    else:
        level_name = (level or os.environ.get("AIRLOG_LEVEL") or "INFO").upper()
        numeric_level = getattr(logging, level_name, logging.INFO)
        if not isinstance(numeric_level, int):
            numeric_level = logging.INFO

    log_dir = _resolve_log_dir()
    log_path = os.path.join(log_dir, "osinit.log")

    formatter = logging.Formatter(_DEFAULT_FMT, datefmt=_DATEFMT)

    root = logging.getLogger()  # o logger root real do Python
    root.setLevel(numeric_level)

    # Remover apenas handlers instalados por esta função (num setup anterior),
    # preservando handlers do processo que hospeda a app.
    for h in _handlers:
        root.removeHandler(h)
    _handlers.clear()

    # File handler rotativo
    try:
        fh = logging.handlers.RotatingFileHandler(
            log_path,
            encoding="utf-8",
            maxBytes=max_bytes,
            backupCount=backup_count,
        )
        fh.setFormatter(formatter)
        fh.setLevel(numeric_level)
        root.addHandler(fh)
        _handlers.append(fh)
    except OSError:
        # Sem permissão de escrita — segue sem ficheiro
        pass

    # Stderr handler (quando há consola)
    if log_to_stderr and sys.stderr is not None:
        sh = logging.StreamHandler(stream=sys.stderr)
        sh.setFormatter(formatter)
        sh.setLevel(numeric_level)
        root.addHandler(sh)
        _handlers.append(sh)

    _initialised = True
    root.info("airlog inicializado nivel=%s ficheiro=%s", level_name, log_path)
    return root


def get_logger(name: str = "airlog") -> logging.Logger:
    """Devolve um logger com o nome pedido (cria a raiz na primeira chamada).

    Os loggers são filhos do logger root do Python, então herdam os handlers
    de ficheiro/stderr automaticamente. Usa nomes como "airlog.tools" para
    distinguir módulos no output.
    """
    if not _initialised:
        setup_logging()
    if not name.startswith("airlog"):
        name = f"airlog.{name}"
    return logging.getLogger(name)


def log_event(category: str, message: str, **fields) -> None:
    """Atalho: log estruturado como JSON numa linha (formato legível).

    Exemplo:
        log_event("login", "utilizador autenticado", user="alice", ip="1.2.3.4")
    """
    log = get_logger("airlog.event")
    parts = [f"{k}={v!r}" for k, v in fields.items()]
    parts_str = " ".join(parts)
    log.info("%s | %s | %s", category, message, parts_str)


def shutdown() -> None:
    """Fecha handlers (chame no fim do processo, opcional)."""
    root = logging.getLogger()  # root logger real
    for h in list(_handlers):
        try:
            h.close()
        except Exception:
            pass
        root.removeHandler(h)
    _handlers.clear()
    global _initialised
    _initialised = False
