"""Testes para NtfySync (fallback offline)."""
from __future__ import annotations

import time
import urllib.error
import urllib.request

import pytest

import Versionv3


class FakeResponse:
    def __init__(self, lines):
        self._lines = [l.encode() for l in lines]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __iter__(self):
        return iter(self._lines)


def test_ntfy_sync_offline_no_crash(monkeypatch):
    def fake_urlopen(req, timeout=60):
        raise urllib.error.URLError("offline")
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    received = []
    sync = Versionv3.NtfySync("test-topic", "tester", lambda m: received.append(m), lambda p: received.append(p))
    sync.iniciar()
    time.sleep(0.5)
    # não deve ter lançado exceção
    sync.parar()


def test_ntfy_sync_receives_message(monkeypatch):
    lines = [
        '{"event":"message","message":"{\\"type\\":\\"chat\\",\\"id\\":\\"m1\\",\\"channel\\":\\"geral\\",\\"author\\":\\"bob\\",\\"text\\":\\"hi\\",\\"ts\\":\\"t\\"}"}' + chr(10),
    ]

    def fake_urlopen(req, timeout=60):
        return FakeResponse(lines)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    received = []
    sync = Versionv3.NtfySync("test-topic", "alice", lambda m: received.append(m), lambda p: received.append(p))
    sync.iniciar()
    time.sleep(1)
    sync.parar()
    # o id m1 não está no _vistos do alice, deve ser processado
    assert any(isinstance(r, dict) and r.get("id") == "m1" for r in received)
