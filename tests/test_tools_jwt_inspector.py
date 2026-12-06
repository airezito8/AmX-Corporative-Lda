import base64
import hashlib
import hmac
import json

import pytest

from tools_jwt_inspector import inspect_jwt


def _make_jwt(header: dict, payload: dict, secret: str = "segredo") -> str:
    h = base64.urlsafe_b64encode(json.dumps(header).encode()).rstrip(b"=").decode()
    p = base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b"=").decode()
    sig = hmac.new(secret.encode(), f"{h}.{p}".encode(), hashlib.sha256).digest()
    s = base64.urlsafe_b64encode(sig).rstrip(b"=").decode()
    return f"{h}.{p}.{s}"


def test_inspect_valid_jwt_and_signature():
    token = _make_jwt({"alg": "HS256", "typ": "JWT"}, {"sub": "user1", "exp": 2000000000})
    res = inspect_jwt(token, secret="segredo", now=1000000000)
    assert res["alg"] == "HS256"
    assert res["payload"]["sub"] == "user1"
    assert res["expired"] is False
    assert res["signature_valid"] is True
    assert res["warnings"] == []


def test_inspect_expired_and_wrong_secret():
    token = _make_jwt({"alg": "HS256"}, {"exp": 1000})
    res = inspect_jwt(token, secret="errado", now=2000)
    assert res["expired"] is True
    assert res["signature_valid"] is False
    assert any("expirado" in w.lower() for w in res["warnings"])


def test_inspect_none_alg_warns():
    token = _make_jwt({"alg": "none"}, {"sub": "x"})
    res = inspect_jwt(token, now=0)
    assert any("none" in w.lower() for w in res["warnings"])


def test_inspect_invalid_format_raises():
    with pytest.raises(ValueError):
        inspect_jwt("apenas.dois")
    with pytest.raises(ValueError):
        inspect_jwt("")
