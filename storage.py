"""storage.py — Armazenamento centralizado em SQLite (um único ficheiro).

Todos os dados da app passam a viver numa única base de dados SQLite
(`app_data.db`), em vez de dezenas de ficheiros JSON soltos na pasta.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from typing import Any, Optional

_DB_LOCK = threading.Lock()
_DB_PATH: Optional[str] = None


def init(db_path: str) -> None:
    global _DB_PATH
    _DB_PATH = db_path
    with _DB_LOCK:
        conn = sqlite3.connect(_DB_PATH)
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS store (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            conn.commit()
        finally:
            conn.close()


def _conn() -> sqlite3.Connection:
    if _DB_PATH is None:
        raise RuntimeError("storage.init() nao foi chamado")
    return sqlite3.connect(_DB_PATH)


def get(key: str, default: Any = None) -> Any:
    with _DB_LOCK:
        conn = _conn()
        try:
            cur = conn.execute("SELECT value FROM store WHERE key = ?", (key,))
            row = cur.fetchone()
            if row is None:
                return default
            try:
                return json.loads(row[0])
            except Exception:
                return default
        finally:
            conn.close()


def put(key: str, value: Any) -> None:
    text = json.dumps(value, ensure_ascii=False)
    with _DB_LOCK:
        conn = _conn()
        try:
            conn.execute(
                "INSERT INTO store (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, text),
            )
            conn.commit()
        finally:
            conn.close()


def keys() -> list[str]:
    with _DB_LOCK:
        conn = _conn()
        try:
            cur = conn.execute("SELECT key FROM store")
            return [r[0] for r in cur.fetchall()]
        finally:
            conn.close()


def dump() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k in keys():
        out[k] = get(k)
    return out


def exists(key: str) -> bool:
    with _DB_LOCK:
        conn = _conn()
        try:
            cur = conn.execute("SELECT 1 FROM store WHERE key = ?", (key,))
            return cur.fetchone() is not None
        finally:
            conn.close()


def migrate_from_json(base_dir: str) -> None:
    """Importa todos os *.json existentes em base_dir para a BD (idempotente)."""
    if not os.path.isdir(base_dir):
        return
    for name in os.listdir(base_dir):
        if not name.lower().endswith(".json"):
            continue
        path = os.path.join(base_dir, name)
        if not os.path.isfile(path):
            continue
        if exists(name):
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue
        put(name, data)