"""Higiene do código-fonte: todos os .py devem compilar sem SyntaxWarning.

Cobre também os paths Windows que já estiveram mal escapados no app
principal (o Python transformava `\\r` em carriage return e `\\c` era
inválido), garantindo que o valor em runtime mantém os backslashes.
"""

from __future__ import annotations

import ast
import io
import os
import tokenize
import warnings

import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_SKIP_DIRS = {".git", ".freebuff", "__pycache__", "build", "dist"}


def _source_files():
    for root, dirs, files in os.walk(PROJECT_ROOT):
        dirs[:] = sorted(d for d in dirs if d not in _SKIP_DIRS)
        for name in sorted(files):
            if name.endswith(".py"):
                yield os.path.join(root, name)


def test_all_sources_compile_without_syntax_warnings():
    problems = []
    for path in _source_files():
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            src = fh.read()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                ast.parse(src, filename=path)
            except SyntaxError as exc:
                rel = os.path.relpath(path, PROJECT_ROOT)
                problems.append(f"{rel}:{exc.lineno}: {exc.msg}")
                continue
        for warning in caught:
            if issubclass(warning.category, SyntaxWarning):
                rel = os.path.relpath(path, PROJECT_ROOT)
                problems.append(f"{rel}:{warning.lineno}: {warning.message}")

    assert not problems, (
        "código-fonte com avisos/erros de sintaxe:\n" + "\n".join(problems)
    )


def test_no_deprecated_utcnow_usage():
    """datetime.utcnow() está obsoleto desde o Python 3.12."""
    offenders = []
    for path in _source_files():
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            src = fh.read()
        try:
            tokens = tokenize.generate_tokens(io.StringIO(src).readline)
            for tok in tokens:
                if tok.type == tokenize.NAME and tok.string == "utcnow":
                    rel = os.path.relpath(path, PROJECT_ROOT)
                    offenders.append(f"{rel}:{tok.start[0]}")
        except (tokenize.TokenError, IndentationError):
            continue
    assert not offenders, (
        "usar datetime.now(datetime.timezone.utc): " + ", ".join(offenders)
    )


def test_windows_paths_keep_their_backslashes():
    """Os paths do TPM/FTK têm de manter `\\\\` na string avaliada."""
    path = os.path.join(PROJECT_ROOT, "Versionv3.py")
    if not os.path.exists(path):
        pytest.skip("Versionv3.py em falta")
    with open(path, "r", encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), filename=path)
    values = [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    ]

    tpm = "\\\\root\\cimv2\\security\\microsofttpm"
    ftk = "\\\\.\\PHYSICALDRIVE1"
    assert any(tpm in value for value in values), "namespace do TPM perdeu backslashes"
    assert any(ftk in value for value in values), "path do PHYSICALDRIVE perdeu backslashes"
