"""Configuração partilhada para os testes pytest da AmX Corporative Lda.

Fornece fixtures que isolam estado em directórios temporários para que os
testes não toquem em ficheiros reais do utilizador (api_config.json,
jwt_secret.key, refresh_tokens.json, etc.).
"""

from __future__ import annotations

import os
import sys
import tempfile
import shutil
import pytest


# Garantir que a raiz do projecto E a pasta tests estão no sys.path
# para que `from _helpers import ...` funcione em qualquer CWD.
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
for path in (PROJECT_ROOT, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)


@pytest.fixture
def tmp_dir():
    """Directório temporário isolado, removido no fim do teste."""
    d = tempfile.mkdtemp(prefix="osinit_test_")
    try:
        yield d
    finally:
        shutil.rmtree(d, ignore_errors=True)


@pytest.fixture
def isolated_cwd(tmp_dir, monkeypatch):
    """Muda o CWD para um directório temporário durante o teste."""
    monkeypatch.chdir(tmp_dir)
    yield tmp_dir
