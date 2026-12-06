"""Testes de integração para o módulo storage (app_data.db)."""
from __future__ import annotations

import json
import os
import tempfile

import pytest

import storage


@pytest.fixture
def tmp_db(tmp_path):
    db = tmp_path / "app_data.db"
    storage.init(str(db))
    return db


def test_put_and_get(tmp_db):
    storage.put("foo.json", {"a": 1, "b": [2, 3]})
    assert storage.get("foo.json") == {"a": 1, "b": [2, 3]}


def test_get_default_when_missing(tmp_db):
    assert storage.get("missing.json", default=42) == 42
    assert storage.get("missing2.json") is None


def test_exists(tmp_db):
    assert not storage.exists("x.json")
    storage.put("x.json", 1)
    assert storage.exists("x.json")


def test_put_overwrites(tmp_db):
    storage.put("k.json", "v1")
    storage.put("k.json", "v2")
    assert storage.get("k.json") == "v2"


def test_migrate_from_json(tmp_path, tmp_db):
    # criar JSON antigo
    (tmp_path / "legacy.json").write_text(json.dumps({"legacy": True}), encoding="utf-8")
    storage.migrate_from_json(str(tmp_path))
    assert storage.exists("legacy.json")
    assert storage.get("legacy.json") == {"legacy": True}


def test_migrate_idempotent(tmp_path, tmp_db):
    (tmp_path / "legacy.json").write_text(json.dumps({"legacy": True}), encoding="utf-8")
    storage.migrate_from_json(str(tmp_path))
    # alterar BD
    storage.put("legacy.json", {"legacy": False})
    # re-migrar não deve sobrescrever
    storage.migrate_from_json(str(tmp_path))
    assert storage.get("legacy.json") == {"legacy": False}


def test_init_required():
    # reset
    storage._DB_PATH = None  # type: ignore
    with pytest.raises(RuntimeError):
        storage.get("x")
