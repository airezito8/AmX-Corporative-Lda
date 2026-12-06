"""Testes para load_json / save_json (I/O atómico)."""

from __future__ import annotations

import json
import os

import pytest

from _helpers import load_json, save_json


def test_save_creates_file(tmp_dir):
    p = os.path.join(tmp_dir, "data.json")
    save_json(p, {"a": 1, "b": [1, 2, 3]})
    assert os.path.exists(p)
    with open(p, "r", encoding="utf-8") as f:
        content = f.read()
    parsed = json.loads(content)
    assert parsed == {"a": 1, "b": [1, 2, 3]}


def test_load_returns_default_when_missing(tmp_dir):
    p = os.path.join(tmp_dir, "missing.json")
    assert load_json(p) == []
    assert load_json(p, default={"x": 1}) == {"x": 1}


def test_save_then_load_roundtrip(tmp_dir):
    p = os.path.join(tmp_dir, "roundtrip.json")
    data = {"items": [{"id": 1, "name": "alpha"}, {"id": 2, "name": "beta"}]}
    save_json(p, data)
    loaded = load_json(p, default={})
    assert loaded == data


def test_load_handles_corrupt_json(tmp_dir):
    p = os.path.join(tmp_dir, "bad.json")
    with open(p, "w", encoding="utf-8") as f:
        f.write("{ this is not valid JSON")
    # Não deve explodir — devolve o default
    assert load_json(p, default=[]) == []


def test_save_unicode_is_preserved(tmp_dir):
    p = os.path.join(tmp_dir, "uni.json")
    save_json(p, {"msg": "Olá, isto são teste com ção e 漢字"})
    loaded = load_json(p, default={})
    assert loaded["msg"] == "Olá, isto são teste com ção e 漢字"


def test_save_overwrites_existing(tmp_dir):
    p = os.path.join(tmp_dir, "over.json")
    save_json(p, {"v": 1})
    save_json(p, {"v": 2})
    assert load_json(p, default={})["v"] == 2


def test_save_is_atomic_no_tmp_leftover(tmp_dir):
    """Após save_json, não deve ficar um .tmp no directório."""
    p = os.path.join(tmp_dir, "atomic.json")
    save_json(p, {"x": 1})
    files = os.listdir(tmp_dir)
    assert files == ["atomic.json"]


def test_save_creates_parent_dirs(tmp_dir):
    """save_json deve criar directórios pai se faltarem."""
    nested = os.path.join(tmp_dir, "a", "b", "c", "d.json")
    save_json(nested, {"deep": True})
    assert os.path.exists(nested)
    assert load_json(nested, default={})["deep"] is True
