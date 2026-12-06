"""Testes para os ficheiros de schema (*.schema) e validação leve dos JSON reais."""

from __future__ import annotations

import json
import os

import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _load(name):
    with open(os.path.join(PROJECT_ROOT, name), "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.skipif(
    not os.path.exists(os.path.join(PROJECT_ROOT, "iptv.json")),
    reason="iptv.json migrado para app_data.db",
)
def test_iptv_json_is_valid_json():
    data = _load("iptv.json")
    assert isinstance(data, (list, dict))


@pytest.mark.skipif(
    not os.path.exists(os.path.join(PROJECT_ROOT, "radio.json")),
    reason="radio.json migrado para app_data.db",
)
def test_radio_json_is_valid_json():
    data = _load("radio.json")
    assert isinstance(data, (list, dict))


def test_iptv_schema_is_valid_json():
    data = _load("iptv.json.schema")
    assert "ficheiro" in data
    assert data["ficheiro"] == "iptv.json"


def test_radio_schema_is_valid_json():
    data = _load("radio.json.schema")
    assert "ficheiro" in data
    assert data["ficheiro"] == "radio.json"


def test_notifications_schema_has_timestamp():
    data = _load("notifications.json.schema")
    assert data.get("ficheiro") == "notifications.json"
    assert "actualizado" in data


@pytest.mark.skipif(
    not os.path.exists(os.path.join(PROJECT_ROOT, "iptv.json")),
    reason="iptv.json em falta",
)
def test_iptv_entries_have_required_fields_when_list():
    """Se iptv.json for uma lista, cada entrada deve ter 'url' (não-vazia)."""
    data = _load("iptv.json")
    if isinstance(data, list):
        for i, entry in enumerate(data):
            assert isinstance(entry, dict), f"entrada #{i} não é dict"
            assert entry.get("url"), f"entrada #{i} sem url: {entry}"
