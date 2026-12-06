"""Testes para airlog.py."""

from __future__ import annotations

import logging
import os
import re

import pytest

import airlog


@pytest.fixture(autouse=True)
def _reset_airlog(monkeypatch):
    """Reset do estado global entre testes."""
    # Aponta o log dir para tmp_dir para não poluir a repo
    monkeypatch.setenv("AIRLOG_DIR", "")
    airlog.shutdown()
    yield
    airlog.shutdown()


def test_get_logger_returns_logger():
    log = airlog.get_logger("test.module")
    assert isinstance(log, logging.Logger)
    # Os nomes recebem automaticamente o prefixo "airlog." para identificação
    assert log.name == "airlog.test.module"


def test_get_logger_already_prefixed():
    """Se o utilizador já puser 'airlog.', não duplicamos o prefixo."""
    log = airlog.get_logger("airlog.x")
    assert log.name == "airlog.x"


def _use_tmp_log_dir(tmp_dir, monkeypatch):
    """Aponta o AIRLOG_DIR para tmp_dir (apaga qualquer valor anterior)."""
    monkeypatch.setenv("AIRLOG_DIR", os.path.join(tmp_dir, "logs"))


def test_setup_creates_log_dir(tmp_dir, monkeypatch):
    _use_tmp_log_dir(tmp_dir, monkeypatch)
    airlog.setup_logging(level="DEBUG")
    assert os.path.isdir(os.path.join(tmp_dir, "logs"))


def test_setup_writes_log_file(tmp_dir, monkeypatch):
    _use_tmp_log_dir(tmp_dir, monkeypatch)
    airlog.setup_logging(level="DEBUG")
    log = airlog.get_logger("test")
    log.info("hello world")
    # Força o flush
    for h in log.handlers + logging.getLogger("airlog").handlers:
        h.flush()

    log_path = os.path.join(tmp_dir, "logs", "osinit.log")
    assert os.path.exists(log_path)
    with open(log_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert "hello world" in content


def test_log_format_includes_level_and_message(tmp_dir, monkeypatch):
    _use_tmp_log_dir(tmp_dir, monkeypatch)
    airlog.setup_logging(level="DEBUG")
    log = airlog.get_logger("test.format")
    log.warning("aviso importante")
    for h in logging.getLogger("airlog").handlers:
        h.flush()

    log_path = os.path.join(tmp_dir, "logs", "osinit.log")
    with open(log_path, "r", encoding="utf-8") as f:
        line = [l for l in f.read().splitlines() if "aviso importante" in l][0]
    assert "WARNING" in line
    assert "test.format" in line
    assert "aviso importante" in line


def test_setup_is_idempotent(tmp_dir, monkeypatch):
    """Chamar setup_logging() duas vezes não deve duplicar handlers."""
    _use_tmp_log_dir(tmp_dir, monkeypatch)
    airlog.setup_logging()
    h1 = list(logging.getLogger("airlog").handlers)
    airlog.setup_logging()
    h2 = list(logging.getLogger("airlog").handlers)
    assert len(h1) == len(h2)
    assert h1 == h2


def test_log_event_formats_fields(tmp_dir, monkeypatch):
    _use_tmp_log_dir(tmp_dir, monkeypatch)
    airlog.setup_logging(level="DEBUG")
    airlog.log_event("login", "ok", user="alice", ip="1.2.3.4")
    for h in logging.getLogger("airlog").handlers:
        h.flush()
    log_path = os.path.join(tmp_dir, "logs", "osinit.log")
    with open(log_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert "login" in content
    assert "ok" in content
    assert "user='alice'" in content
    assert "ip='1.2.3.4'" in content


def test_log_level_filters_messages(tmp_dir, monkeypatch):
    _use_tmp_log_dir(tmp_dir, monkeypatch)
    airlog.setup_logging(level="WARNING")
    log = airlog.get_logger("test.level")
    log.info("não deve aparecer")
    log.warning("deve aparecer")
    for h in logging.getLogger("airlog").handlers:
        h.flush()
    log_path = os.path.join(tmp_dir, "logs", "osinit.log")
    with open(log_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert "não deve aparecer" not in content
    assert "deve aparecer" in content


def test_resolve_log_dir_returns_existing_dir(tmp_dir, monkeypatch):
    _use_tmp_log_dir(tmp_dir, monkeypatch)
    d = airlog._resolve_log_dir()
    assert os.path.isdir(d)
    assert d.endswith("logs")


def test_environment_level_override(tmp_dir, monkeypatch):
    _use_tmp_log_dir(tmp_dir, monkeypatch)
    monkeypatch.setenv("AIRLOG_LEVEL", "DEBUG")
    airlog.setup_logging()  # sem level explícito
    log = airlog.get_logger("test.env")
    log.debug("deve aparecer com env DEBUG")
    for h in logging.getLogger("airlog").handlers:
        h.flush()
    log_path = os.path.join(tmp_dir, "logs", "osinit.log")
    with open(log_path, "r", encoding="utf-8") as f:
        assert "deve aparecer com env DEBUG" in f.read()
