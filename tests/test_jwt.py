"""Testes para a implementação JWT HS256 da AmX Corporative Lda."""

from __future__ import annotations

import time

import pytest

from _helpers import (
    b64url_decode,
    b64url_encode,
    jwt_decode,
    jwt_encode,
    new_jwt_secret,
)


SECRET = "a-very-secret-test-key-at-least-32-chars-long"


def test_encode_decode_roundtrip():
    payload = {"sub": "aires", "role": "admin"}
    token = jwt_encode(payload, SECRET)
    decoded = jwt_decode(token, SECRET)
    assert decoded is not None
    assert decoded["sub"] == "aires"
    assert decoded["role"] == "admin"
    assert decoded["iss"] == "AMX-CORPORATIVE"
    assert "iat" in decoded
    assert "exp" in decoded


def test_token_has_three_parts():
    token = jwt_encode({"sub": "x"}, SECRET)
    assert token.count(".") == 2
    assert len(token.split(".")) == 3


def test_tampered_payload_is_rejected():
    """Mexer no payload sem o segredo correcto deve invalidar a assinatura."""
    token = jwt_encode({"sub": "alice", "role": "user"}, SECRET)
    h, p, s = token.split(".")
    # Decodificar payload, mudar role, recodificar
    raw = b64url_decode(p).decode("utf-8")
    import json
    tampered = json.loads(raw)
    tampered["role"] = "admin"
    new_p = b64url_encode(json.dumps(tampered).encode())
    tampered_token = f"{h}.{new_p}.{s}"
    assert jwt_decode(tampered_token, SECRET) is None


def test_tampered_signature_is_rejected():
    token = jwt_encode({"sub": "x"}, SECRET)
    h, p, s = token.split(".")
    bad = f"{h}.{p}.{s[:-4]}AAAA"
    assert jwt_decode(bad, SECRET) is None


def test_wrong_secret_is_rejected():
    token = jwt_encode({"sub": "x"}, SECRET)
    assert jwt_decode(token, "different-secret-but-also-32+chars") is None


def test_expired_token_is_rejected():
    """TTL negativo produz um token imediatamente expirado."""
    token = jwt_encode({"sub": "x"}, SECRET, ttl_hours=-1)
    assert jwt_decode(token, SECRET, verify_exp=True) is None


def test_expired_token_with_verify_exp_false_passes():
    """Se verify_exp=False, um token expirado é devolvido na mesma."""
    token = jwt_encode({"sub": "x"}, SECRET, ttl_hours=-1)
    decoded = jwt_decode(token, SECRET, verify_exp=False)
    assert decoded is not None
    assert decoded["sub"] == "x"


def test_malformed_tokens_return_none():
    assert jwt_decode("not-a-jwt", SECRET) is None
    assert jwt_decode("only.two", SECRET) is None
    assert jwt_decode("a.b.c.d", SECRET) is None
    assert jwt_decode("", SECRET) is None
    assert jwt_decode(None, SECRET) is None
    assert jwt_decode(12345, SECRET) is None


def test_unsupported_algorithm_is_rejected():
    """Header 'alg':'none' (ou outro) deve ser rejeitado mesmo com a forma certa."""
    import base64, hmac as h
    header = b64url_encode(b'{"alg":"none","typ":"JWT"}')
    payload = b64url_encode(b'{"sub":"x"}')
    token = f"{header}.{payload}.{b64url_encode(b'fake-sig')}"
    assert jwt_decode(token, SECRET) is None


def test_new_jwt_secret_is_long_enough():
    s = new_jwt_secret()
    assert len(s) >= 64
    assert all(c in "0123456789abcdef" for c in s)


def test_new_jwt_secret_is_random():
    """Duas chamadas devem produzir segredos diferentes."""
    assert new_jwt_secret() != new_jwt_secret()


def test_ttl_is_honoured():
    """O campo 'exp' deve corresponder ao ttl_hours pedido."""
    before = int(time.time())
    token = jwt_encode({"sub": "x"}, SECRET, ttl_hours=0.5)  # 30 min
    decoded = jwt_decode(token, SECRET)
    assert decoded is not None
    # exp deve estar entre (before + 30min - 1) e (before + 30min + 5)
    expected_min = before + int(0.5 * 3600) - 1
    expected_max = before + int(0.5 * 3600) + 5
    assert expected_min <= decoded["exp"] <= expected_max
