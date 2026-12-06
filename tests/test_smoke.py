"""Smoke tests: o ficheiro principal deve pelo menos fazer parse de Python."""

from __future__ import annotations

import ast
import os

import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def test_versionv3_parses_as_python():
    """Versionv3.py deve ser sintacticamente válido como Python."""
    p = os.path.join(PROJECT_ROOT, "Versionv3.py")
    if not os.path.exists(p):
        pytest.skip("Versionv3.py em falta")
    with open(p, "r", encoding="utf-8") as f:
        src = f.read()
    # AST parse: não executa, só verifica sintaxe
    ast.parse(src)


def test_painel_app_parses_as_python():
    p = os.path.join(PROJECT_ROOT, "painel_app.py")
    if not os.path.exists(p):
        pytest.skip("painel_app.py em falta")
    with open(p, "r", encoding="utf-8") as f:
        src = f.read()
    ast.parse(src)


def test_generate_embedded_parses_as_python():
    p = os.path.join(PROJECT_ROOT, "generate_embedded.py")
    with open(p, "r", encoding="utf-8") as f:
        ast.parse(f.read())


def test_helpers_module_imports_cleanly():
    """O _helpers.py deve poder ser importado sem side-effects."""
    import importlib
    import sys
    sys.path.insert(0, os.path.join(PROJECT_ROOT, "tests"))
    mod = importlib.import_module("_helpers")
    assert hasattr(mod, "jwt_encode")
    assert hasattr(mod, "jwt_decode")
    assert hasattr(mod, "hash_password")
    assert hasattr(mod, "verify_password")
    assert hasattr(mod, "load_json")
    assert hasattr(mod, "save_json")
    assert hasattr(mod, "safe_numero")
    assert hasattr(mod, "normalize_iptv_entry")


def test_all_test_helpers_present():
    """Garante que o ficheiro _helpers tem todas as funções esperadas."""
    import importlib
    import sys
    sys.path.insert(0, os.path.join(PROJECT_ROOT, "tests"))
    mod = importlib.import_module("_helpers")
    required = [
        "b64url_encode", "b64url_decode",
        "jwt_encode", "jwt_decode", "new_jwt_secret",
        "hash_password", "verify_password",
        "load_json", "save_json",
        "safe_numero", "normalize_iptv_entry",
    ]
    for name in required:
        assert hasattr(mod, name), f"_helpers em falta: {name}"
