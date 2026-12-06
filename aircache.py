"""aircache.py — Cache persistente em disco com TTL.

Guarda respostas chaveadas por um nome lógico + parâmetros, num directório
configurável. Cada entrada tem um timestamp; expiração é lazy (verificada
no `get`) e proativa (sweep explícito disponível).

Uso básico:
    from aircache import DiskCache

    cache = DiskCache()  # default: ./cache/
    cache.set("whois:example.com", {"registrar": "ACME"}, ttl_seconds=3600)
    data = cache.get("whois:example.com")  # devolve ou None se expirado

Características:
    - Sem dependências externas (pickle + json como fallback)
    - TTL por entrada
    - Chave baseada em SHA-1 do nome + params (segura, sem caracteres inválidos)
    - Sweep para limpar expirados
    - Thread-safe (lock global)
    - Resolve directório: AIRLOG_DIR-style (cache/ ao lado do módulo)
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from typing import Any, Optional


_CACHE_VERSION = 1


def _default_cache_dir() -> str:
    """Resolve o directório de cache: ./cache/ (ou %APPDATA%/AMX-CORPORATIVE/cache em frozen)."""
    import sys
    env_dir = os.environ.get("AIRCACHE_DIR")
    if env_dir:
        d = env_dir
    elif getattr(sys, "frozen", False):
        appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
        d = os.path.join(appdata, "AMX-CORPORATIVE", "cache")
    else:
        try:
            here = os.path.dirname(os.path.abspath(__file__))
        except NameError:
            here = os.getcwd()
        d = os.path.join(here, "cache")
    os.makedirs(d, exist_ok=True)
    return d


def _make_key(name: str, params: Any = None) -> str:
    """Gera uma chave de ficheiro segura a partir de name + params.

    `default=str` permite params não-JSON (datas, paths) sem rebentar.
    """
    payload = json.dumps(
        {"n": name, "p": params}, sort_keys=True, ensure_ascii=False, default=str
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    # Prefixar com nome curto para debugging humano (até 40 chars, seguro)
    short = "".join(c if c.isalnum() else "_" for c in name)[:40]
    return f"{short}__{digest}.cache.json"


def _unlink(path: str) -> None:
    """Remove um ficheiro ignorando erros (o cache é best-effort)."""
    try:
        os.remove(path)
    except OSError:
        pass


class CacheEntry:
    """Estrutura interna de uma entrada em cache."""

    __slots__ = ("value", "expires_at", "stored_at")

    def __init__(
        self,
        value: Any,
        ttl_seconds: Optional[float] = None,
        stored_at: Optional[float] = None,
        expires_at: Optional[float] = None,
    ):
        self.value = value
        self.stored_at = stored_at if stored_at is not None else time.time()
        if expires_at is not None:
            # Restaurado de dict — usa o expires_at gravado
            self.expires_at = expires_at
        elif ttl_seconds is not None:
            self.expires_at = self.stored_at + ttl_seconds
        else:
            self.expires_at = float("inf")

    def is_expired(self, now: Optional[float] = None) -> bool:
        # `now=0.0` é um instante válido, por isso não usar `now or time.time()`.
        return self.expires_at < (time.time() if now is None else now)

    def to_dict(self) -> dict:
        return {
            "v": _CACHE_VERSION,
            "value": self.value,
            "expires_at": self.expires_at,
            "stored_at": self.stored_at,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "CacheEntry":
        """Reconstrói uma entrada, tolerando campos em falta ou inválidos."""
        stored_at = d.get("stored_at")
        if not isinstance(stored_at, (int, float)):
            stored_at = time.time()
        try:
            expires_at = float(d.get("expires_at"))
        except (TypeError, ValueError):
            expires_at = float("inf")
        return cls(
            value=d.get("value"),
            stored_at=stored_at,
            expires_at=expires_at,
        )


class DiskCache:
    """Cache persistente em disco, thread-safe."""

    def __init__(self, cache_dir: Optional[str] = None):
        self.cache_dir = cache_dir or _default_cache_dir()
        os.makedirs(self.cache_dir, exist_ok=True)
        self._lock = threading.Lock()

    # ── API pública ─────────────────────────────────────────────────────

    def get(self, name: str, params: Any = None) -> Optional[Any]:
        """Devolve o valor em cache ou None se ausente/expirado."""
        path = self._path_for(name, params)
        with self._lock:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    raw = json.load(f)
            except FileNotFoundError:
                return None
            except (json.JSONDecodeError, OSError):
                # Ficheiro corrompido: remover (nunca mais seria legível)
                _unlink(path)
                return None
            if (
                not isinstance(raw, dict)
                or raw.get("v") != _CACHE_VERSION
                or "value" not in raw
            ):
                # Estrutura/versão inválida: descartar
                _unlink(path)
                return None
            entry = CacheEntry.from_dict(raw)
            if entry.is_expired():
                _unlink(path)  # lazy delete
                return None
            return entry.value

    def set(
        self,
        name: str,
        value: Any,
        params: Any = None,
        ttl_seconds: Optional[float] = None,
    ) -> str:
        """Guarda `value` com TTL opcional. Devolve o path."""
        path = self._path_for(name, params)
        entry = CacheEntry(value, ttl_seconds, time.time())
        with self._lock:
            tmp = path + ".tmp"
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(entry.to_dict(), f, ensure_ascii=False)
                os.replace(tmp, path)
            except OSError:
                # Não deixar ficheiros .tmp órfãos para trás
                _unlink(tmp)
        return path

    def delete(self, name: str, params: Any = None) -> bool:
        """Remove uma entrada. Devolve True se existia."""
        path = self._path_for(name, params)
        with self._lock:
            try:
                os.remove(path)
                return True
            except FileNotFoundError:
                return False

    def clear(self) -> int:
        """Apaga TUDO no directório de cache. Devolve nº entradas removidas."""
        with self._lock:
            count = 0
            for fname in os.listdir(self.cache_dir):
                if fname.endswith(".cache.json"):
                    try:
                        os.remove(os.path.join(self.cache_dir, fname))
                        count += 1
                    except OSError:
                        pass
            return count

    def sweep_expired(self) -> int:
        """Remove entradas expiradas. Devolve nº entradas removidas."""
        with self._lock:
            removed = 0
            now = time.time()
            for fname in os.listdir(self.cache_dir):
                if not fname.endswith(".cache.json"):
                    continue
                full = os.path.join(self.cache_dir, fname)
                try:
                    with open(full, "r", encoding="utf-8") as f:
                        raw = json.load(f)
                except (json.JSONDecodeError, OSError):
                    continue
                if not isinstance(raw, dict):
                    continue
                if raw.get("expires_at", float("inf")) < now:
                    try:
                        os.remove(full)
                        removed += 1
                    except OSError:
                        pass
            return removed

    def stats(self) -> dict:
        """Devolve estatísticas sobre o estado actual do cache."""
        total = 0
        expired = 0
        bytes_total = 0
        now = time.time()
        with self._lock:
            for fname in os.listdir(self.cache_dir):
                if not fname.endswith(".cache.json"):
                    continue
                total += 1
                full = os.path.join(self.cache_dir, fname)
                try:
                    bytes_total += os.path.getsize(full)
                    with open(full, "r", encoding="utf-8") as f:
                        raw = json.load(f)
                    if isinstance(raw, dict) and raw.get("expires_at", float("inf")) < now:
                        expired += 1
                except (OSError, json.JSONDecodeError):
                    pass
        return {
            "total": total,
            "expired": expired,
            "size_bytes": bytes_total,
            "cache_dir": self.cache_dir,
        }

    # ── Internos ────────────────────────────────────────────────────────

    def _path_for(self, name: str, params: Any) -> str:
        key = _make_key(name, params)
        return os.path.join(self.cache_dir, key)
