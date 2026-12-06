"""Testes para generate_embedded.py."""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

GENERATE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "generate_embedded.py")
)


def test_generate_script_exists():
    assert os.path.exists(GENERATE)


def test_generate_help_works():
    """--help deve correr sem erro."""
    r = subprocess.run(
        [sys.executable, GENERATE, "--help"],
        capture_output=True, text=True, timeout=10,
    )
    assert r.returncode == 0
    assert "--src" in r.stdout
    assert "--out" in r.stdout


def test_generate_embedded_produces_valid_python(tmp_dir):
    """Cria uma mini-pasta de scripts e verifica que o output é executável."""
    src = os.path.join(tmp_dir, "src")
    os.makedirs(os.path.join(src, "sub"))
    with open(os.path.join(src, "a.py"), "w", encoding="utf-8") as f:
        f.write("print('hello a')\n")
    with open(os.path.join(src, "sub", "b.py"), "w", encoding="utf-8") as f:
        f.write("print('hello b')\n")

    out = os.path.join(tmp_dir, "out.py")
    r = subprocess.run(
        [sys.executable, GENERATE, "--src", src, "--out", out],
        capture_output=True, text=True, timeout=10,
    )
    assert r.returncode == 0, r.stderr
    assert os.path.exists(out)

    with open(out, "r", encoding="utf-8") as fh:
        content = fh.read()
    assert "EMBEDDED_SCRIPTS = {" in content
    assert "'a.py'" in content
    assert "'sub/b.py'" in content

    # Output deve ser Python válido e executável
    ns: dict = {}
    exec(content, ns)
    assert isinstance(ns["EMBEDDED_SCRIPTS"], dict)
    assert ns["EMBEDDED_SCRIPTS"]["a.py"].strip() == "print('hello a')"


def test_generate_excludes_pattern(tmp_dir):
    """Ficheiros que casam com --exclude devem ser omitidos."""
    src = os.path.join(tmp_dir, "src")
    os.makedirs(src)
    with open(os.path.join(src, "good.py"), "w", encoding="utf-8") as f:
        f.write("# include\n")
    with open(os.path.join(src, "_skip.py"), "w", encoding="utf-8") as f:
        f.write("# exclude\n")

    out = os.path.join(tmp_dir, "out.py")
    r = subprocess.run(
        [sys.executable, GENERATE, "--src", src, "--out", out, "--exclude", "_*.py"],
        capture_output=True, text=True, timeout=10,
    )
    assert r.returncode == 0, r.stderr
    with open(out, "r", encoding="utf-8") as fh:
        content = fh.read()
    assert "'good.py'" in content
    assert "_skip.py" not in content


def test_generate_skips_too_large(tmp_dir):
    """Ficheiros maiores que --max-bytes devem ser pulados."""
    src = os.path.join(tmp_dir, "src")
    os.makedirs(src)
    with open(os.path.join(src, "big.py"), "w", encoding="utf-8") as f:
        f.write("# " + "x" * 5000)
    with open(os.path.join(src, "small.py"), "w", encoding="utf-8") as f:
        f.write("# tiny\n")

    out = os.path.join(tmp_dir, "out.py")
    r = subprocess.run(
        [sys.executable, GENERATE, "--src", src, "--out", out, "--max-bytes", "1000"],
        capture_output=True, text=True, timeout=10,
    )
    assert r.returncode == 0, r.stderr
    with open(out, "r", encoding="utf-8") as fh:
        content = fh.read()
    assert "'small.py'" in content
    assert "'big.py'" not in content


def test_generate_dry_run_does_not_write(tmp_dir):
    """--dry-run não deve criar o ficheiro de saída."""
    src = os.path.join(tmp_dir, "src")
    os.makedirs(src)
    with open(os.path.join(src, "x.py"), "w", encoding="utf-8") as f:
        f.write("# x\n")
    out = os.path.join(tmp_dir, "out.py")

    r = subprocess.run(
        [sys.executable, GENERATE, "--src", src, "--out", out, "--dry-run"],
        capture_output=True, text=True, timeout=10,
    )
    assert r.returncode == 0, r.stderr
    assert not os.path.exists(out)
    assert "[dry-run]" in r.stdout


def test_generate_json_output(tmp_dir):
    """--json deve produzir JSON válido em vez de Python literal."""
    src = os.path.join(tmp_dir, "src")
    os.makedirs(src)
    with open(os.path.join(src, "x.py"), "w", encoding="utf-8") as f:
        f.write("# x\n")
    out = os.path.join(tmp_dir, "out.json")

    r = subprocess.run(
        [sys.executable, GENERATE, "--src", src, "--out", out, "--json"],
        capture_output=True, text=True, timeout=10,
    )
    assert r.returncode == 0, r.stderr
    with open(out, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    assert isinstance(data, dict)
    assert "x.py" in data


def test_generate_writes_report(tmp_dir):
    """--report deve produzir um JSON com estatísticas."""
    src = os.path.join(tmp_dir, "src")
    os.makedirs(src)
    with open(os.path.join(src, "x.py"), "w", encoding="utf-8") as f:
        f.write("# x\n")
    out = os.path.join(tmp_dir, "out.py")
    report = os.path.join(tmp_dir, "report.json")

    r = subprocess.run(
        [sys.executable, GENERATE, "--src", src, "--out", out, "--report", report],
        capture_output=True, text=True, timeout=10,
    )
    assert r.returncode == 0, r.stderr
    assert os.path.exists(report)
    with open(report, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    assert data["scripts"] == 1
    assert "report" in data
    assert isinstance(data["report"], list)


def test_generate_handles_missing_src(tmp_dir):
    """Pasta inexistente deve dar exit code != 0."""
    src = os.path.join(tmp_dir, "nao_existe")
    out = os.path.join(tmp_dir, "out.py")
    r = subprocess.run(
        [sys.executable, GENERATE, "--src", src, "--out", out],
        capture_output=True, text=True, timeout=10,
    )
    assert r.returncode != 0
    assert "não encontrada" in r.stderr or "nao encontrada" in r.stderr


def test_generate_handles_invalid_utf8(tmp_dir):
    """Um script com bytes inválidos não deve crashar (errors='replace')."""
    src = os.path.join(tmp_dir, "src")
    os.makedirs(src)
    with open(os.path.join(src, "broken.py"), "wb") as f:
        f.write(b"# invalid utf-8: \xff\xfe\n")
    out = os.path.join(tmp_dir, "out.py")
    r = subprocess.run(
        [sys.executable, GENERATE, "--src", src, "--out", out],
        capture_output=True, text=True, timeout=10,
    )
    assert r.returncode == 0, r.stderr
    with open(out, "r", encoding="utf-8") as fh:
        content = fh.read()
    assert "broken.py" in content


def test_generate_creates_parent_dirs(tmp_dir):
    """Se --out tem subpastas inexistentes, devem ser criadas."""
    src = os.path.join(tmp_dir, "src")
    os.makedirs(src)
    with open(os.path.join(src, "x.py"), "w", encoding="utf-8") as f:
        f.write("# x\n")
    nested = os.path.join(tmp_dir, "deep", "nested", "out.py")

    r = subprocess.run(
        [sys.executable, GENERATE, "--src", src, "--out", nested],
        capture_output=True, text=True, timeout=10,
    )
    assert r.returncode == 0, r.stderr
    assert os.path.exists(nested)


def test_generate_retrocompatibility_default_src():
    """Sem argumentos, deve usar o src default (sem crash por pasta inexistente)."""
    # Não vai encontrar a pasta (estamos num diretório aleatório) — mas
    # deve dar uma mensagem de erro clara, não um traceback confuso.
    r = subprocess.run(
        [sys.executable, GENERATE],
        capture_output=True, text=True, timeout=10,
    )
    # Exit code 2 indica erro bem-tratado
    assert r.returncode == 2
    assert "erro" in r.stderr.lower()
