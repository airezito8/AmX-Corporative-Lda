"""Testes para airplugins.py."""

from __future__ import annotations

import os
import textwrap

import airplugins


def _write(directory: str, name: str, source: str) -> str:
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(textwrap.dedent(source))
    return path


def test_discover_valid_plugin(tmp_dir):
    folder = airplugins.plugin_dir(tmp_dir)
    _write(folder, "bom.py", """
        PLUGIN = {"name": "Bom", "description": "Teste", "version": "1.2"}
        def run(ctx):
            return ctx.get("valor", 0) + 1
    """)
    plugins, errors = airplugins.discover_with_errors(tmp_dir)
    assert not errors
    assert len(plugins) == 1
    assert plugins[0].name == "Bom"
    assert plugins[0].version == "1.2"
    assert airplugins.run_plugin(plugins[0], {"valor": 41}) == 42


def test_invalid_plugin_is_reported_not_raised(tmp_dir):
    folder = airplugins.plugin_dir(tmp_dir)
    _write(folder, "sem_plugin.py", "x = 1\n")
    plugins, errors = airplugins.discover_with_errors(tmp_dir)
    assert plugins == []
    assert len(errors) == 1
    assert "PLUGIN" in errors[0][1]


def test_module_level_run_is_accepted(tmp_dir):
    folder = airplugins.plugin_dir(tmp_dir)
    _write(folder, "simples.py", """
        PLUGIN = {"name": "Simples"}
        def run(ctx):
            return "ok"
    """)
    plugins = airplugins.discover(tmp_dir)
    assert plugins[0].run({}) == "ok"


def test_ensure_plugin_dir_seeds_sample(tmp_dir):
    folder = airplugins.ensure_plugin_dir(tmp_dir)
    assert os.path.isfile(os.path.join(folder, "exemplo_hello.py"))
    assert os.path.isfile(os.path.join(folder, "README.md"))
    plugins = airplugins.discover(tmp_dir)
    assert any(p.name == "Exemplo Hello" for p in plugins)


def test_missing_plugin_dir_returns_empty(tmp_dir):
    assert airplugins.discover(tmp_dir) == []
