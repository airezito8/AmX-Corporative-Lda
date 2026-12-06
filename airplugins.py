"""airplugins.py — Descoberta e execução de plugins externos.

Contrato do plugin (ficheiro .py dentro de plugins/):

    PLUGIN = {
        "name": "Nome",
        "description": "O que faz",
        "version": "1.0",
        "icon": "🔌",              # opcional
    }

    def run(ctx):
        # ctx["app"] é a MainApp; ctx["base_dir"] é a pasta da aplicação
        ...

Um plugin pode devolver uma string curta para ser mostrada ao utilizador.
"""
from __future__ import annotations

import importlib.util
import os
from dataclasses import dataclass
from typing import Callable

README = """# Plugins — AmX Corporative Lda

Coloca aqui ficheiros `.py`. Cada plugin deve definir um dicionário `PLUGIN`
e uma função `run(ctx)`:

```python
PLUGIN = {
    "name": "O meu plugin",
    "description": "Descrição curta",
    "version": "1.0",
    "icon": "🔌",
}

def run(ctx):
    app = ctx["app"]
    return "Olá!"
```

O plugin é carregado quando abres a página **Ferramentas**. Erros de
importação ou de contrato aparecem na descrição da secção e não impedem a app
de arrancar.
"""

SAMPLE = '''"""Plugin de exemplo — apaga ou edita livremente."""
from tkinter import messagebox

PLUGIN = {
    "name": "Exemplo Hello",
    "description": "Plugin de demonstração da API. Abre uma janela simples.",
    "version": "1.0",
    "icon": "🔌",
}


def run(ctx):
    app = ctx.get("app")
    messagebox.showinfo(
        "Plugin de exemplo",
        "Olá da app AmX!\\n\\nEste plugin foi carregado de plugins/exemplo_hello.py.\\n"
        "Edita este ficheiro para criar a tua própria ferramenta.",
        parent=app,
    )
    return "Plugin executado."
'''


@dataclass
class Plugin:
    name: str
    description: str
    version: str
    path: str
    run: Callable
    icon: str = "🔌"


def plugin_dir(base_dir: str) -> str:
    return os.path.join(base_dir, "plugins")


def ensure_plugin_dir(base_dir: str) -> str:
    """Cria a pasta e um plugin de exemplo (sem apagar nada existente)."""
    folder = plugin_dir(base_dir)
    os.makedirs(folder, exist_ok=True)
    readme = os.path.join(folder, "README.md")
    sample = os.path.join(folder, "exemplo_hello.py")
    try:
        if not os.path.exists(readme):
            with open(readme, "w", encoding="utf-8") as fh:
                fh.write(README)
        if not os.path.exists(sample):
            with open(sample, "w", encoding="utf-8") as fh:
                fh.write(SAMPLE)
    except OSError:
        pass
    return folder


def _load(path: str, index: int) -> Plugin:
    stem = os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(f"amx_plugin_{index}_{stem}", path)
    if spec is None or spec.loader is None:
        raise ValueError("não foi possível ler o ficheiro")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    meta = getattr(module, "PLUGIN", None)
    if not isinstance(meta, dict):
        raise ValueError("falta o dicionário PLUGIN")
    runner = meta.get("run") or getattr(module, "run", None)
    if not callable(runner):
        raise ValueError("falta a função run(ctx)")
    name = str(meta.get("name") or stem).strip() or stem
    return Plugin(
        name=name,
        description=str(meta.get("description") or "Sem descrição."),
        version=str(meta.get("version") or "1.0"),
        path=path,
        run=runner,
        icon=str(meta.get("icon") or "🔌"),
    )


def discover_with_errors(base_dir: str) -> tuple[list[Plugin], list[tuple[str, str]]]:
    """Devolve (plugins válidos, [(ficheiro, erro), ...])."""
    folder = plugin_dir(base_dir)
    if not os.path.isdir(folder):
        return [], []
    plugins: list[Plugin] = []
    errors: list[tuple[str, str]] = []
    for index, name in enumerate(sorted(os.listdir(folder))):
        if not name.endswith(".py") or name.startswith("_"):
            continue
        path = os.path.join(folder, name)
        try:
            plugins.append(_load(path, index))
        except Exception as exc:  # plugin inválido não derruba a app
            errors.append((name, str(exc)))
    return plugins, errors


def discover(base_dir: str) -> list[Plugin]:
    return discover_with_errors(base_dir)[0]


def run_plugin(plugin: Plugin, context: dict | None = None):
    return plugin.run(dict(context or {}))
