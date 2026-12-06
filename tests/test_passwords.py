"""Testes para hash_password / verify_password (PBKDF2-HMAC-SHA256)."""

from __future__ import annotations

import pytest

from _helpers import hash_password, verify_password, PBKDF2_ITERATIONS


def test_hash_format_is_salt_dollar_hash():
    h = hash_password("aires123")
    salt, digest = h.split("$", 1)
    assert len(salt) == 32  # 16 bytes hex = 32 chars
    assert len(digest) == 64  # 32 bytes hex = 64 chars


def test_hash_uses_different_salt_each_call():
    a = hash_password("same_password")
    b = hash_password("same_password")
    assert a != b  # porque o salt é aleatório


def test_verify_accepts_correct_password():
    stored = hash_password("correct horse battery staple")
    assert verify_password("correct horse battery staple", stored) is True


def test_verify_rejects_wrong_password():
    stored = hash_password("correct horse battery staple")
    assert verify_password("wrong", stored) is False
    assert verify_password("correct horse", stored) is False
    assert verify_password("", stored) is False


def test_verify_rejects_malformed_stored():
    assert verify_password("any", "not-the-right-format") is False
    assert verify_password("any", "only-one-part") is False
    assert verify_password("any", "") is False
    assert verify_password("any", "zz$yy") is False  # salt não-hex


def test_verify_is_case_sensitive():
    stored = hash_password("Aires123")
    assert verify_password("Aires123", stored) is True
    assert verify_password("aires123", stored) is False


def test_password_with_unicode():
    stored = hash_password("ç ã í õ ü 漢字 🔒")
    assert verify_password("ç ã í õ ü 漢字 🔒", stored) is True
    assert verify_password("ç ã í õ ü 漢字", stored) is False


def test_iteration_count_is_industry_standard():
    """100k iterações é o mínimo recomendado para SHA-256."""
    assert PBKDF2_ITERATIONS >= 100_000
