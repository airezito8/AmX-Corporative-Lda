"""Testes para airupdate."""
from __future__ import annotations

import json
import os
import tempfile

import pytest

import airupdate


def test_parse_version():
    assert airupdate.parse_version("2.3.19") == (2, 3, 19)
    assert airupdate.parse_version("1.0") == (1, 0)
    assert airupdate.parse_version(None) == (0,)


def test_is_newer():
    assert airupdate.is_newer("2.4.0", "2.3.19") is True
    assert airupdate.is_newer("2.3.19", "2.3.19") is False
    assert airupdate.is_newer("2.3.18", "2.3.19") is False


def test_is_blocked():
    assert airupdate.is_blocked({"blocked": True, "message": "no"}) == (True, "no")
    assert airupdate.is_blocked({"disabled": True}) == (True, "")
    assert airupdate.is_blocked({}) == (False, "")
    assert airupdate.is_blocked("not dict") == (False, "")


def test_fetch_manifest_local(tmp_path):
    p = tmp_path / "manifest.json"
    p.write_text(json.dumps({"version": "2.4.0", "url": "http://x", "sha256": "", "notes": "n"}), encoding="utf-8")
    m = airupdate.fetch_manifest(str(p))
    assert m["version"] == "2.4.0"


def test_fetch_manifest_missing_version(tmp_path):
    p = tmp_path / "manifest.json"
    p.write_text(json.dumps({"url": "http://x"}), encoding="utf-8")
    with pytest.raises(ValueError):
        airupdate.fetch_manifest(str(p))


def test_check_update_available(tmp_path):
    p = tmp_path / "manifest.json"
    p.write_text(json.dumps({"version": "9.9.9", "url": "http://x", "sha256": "", "notes": ""}), encoding="utf-8")
    res = airupdate.check(str(p), "2.3.19")
    assert res["update_available"] is True
    assert res["remote_version"] == "9.9.9"


def test_download_sha256_mismatch(tmp_path):
    p = tmp_path / "pkg.bin"
    p.write_bytes(b"hello")
    with pytest.raises(ValueError):
        airupdate.download(str(p), str(tmp_path / "out"), expected_sha256="0" * 64)


def test_download_sha256_ok(tmp_path):
    import hashlib
    p = tmp_path / "pkg.bin"
    p.write_bytes(b"hello")
    sha = hashlib.sha256(b"hello").hexdigest()
    out = airupdate.download(str(p), str(tmp_path / "out"), expected_sha256=sha)
    assert os.path.exists(out)
    assert open(out, "rb").read() == b"hello"
