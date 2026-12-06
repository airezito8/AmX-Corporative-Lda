#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""generate_embedded.py — Gera EMBEDDED_SCRIPTS a partir de uma pasta.

Uso:
    python generate_embedded.py --src <pasta> --out <ficheiro> [--exclude PATTERN]
    python generate_embedded.py --src <pasta> --out <ficheiro> --dry-run

Argumentos:
    --src        Pasta raiz com os scripts .py (obrigatório).
    --out        Ficheiro de saída com o literal Python (obrigatório).
    --exclude    Padrão glob a excluir (pode repetir). Ex: --exclude '*/tests/*'
    --max-bytes  Tamanho máximo por ficheiro a incluir (default 200 KB).
    --dry-run    Não escreve nada; mostra o que seria gerado.
    --json       Em vez de Python, emite um JSON (útil para inspecção).
    --report     Ficheiro JSON com estatísticas (nº scripts, bytes, erros).

Sem dependências externas: só stdlib.

Nota: mantém retrocompatibilidade — quando chamado sem argumentos, usa
a configuração antiga (C:\\Users\\Art_Dpc\\Desktop\\Python -> embedded_block.txt).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Iterable


DEFAULT_SRC = "C:\\Users\\Art_Dpc\\Desktop\\Python"
DEFAULT_OUT = "embedded_block.txt"


def collect_scripts(
    src: str,
    excludes: Iterable[str] = (),
    max_bytes: int = 200 * 1024,
) -> tuple[dict[str, str], list[dict]]:
    """Caminha recursivamente src e devolve (scripts, relatorio).

    Cada entrada em scripts é {caminho_relativo: conteudo}.
    O relatório lista erros e ficheiros demasiado grandes.
    """
    import fnmatch

    scripts: dict[str, str] = {}
    report: list[dict] = []

    if not os.path.isdir(src):
        raise FileNotFoundError(f"Pasta não encontrada: {src}")

    for root, dirs, files in os.walk(src):
        # Aplicar exclusões também às pastas (evita entrar nelas)
        dirs[:] = [
            d for d in dirs
            if not any(fnmatch.fnmatch(os.path.join(root, d), e) for e in excludes)
        ]
        for fname in files:
            if not fname.endswith(".py"):
                continue
            full = os.path.join(root, fname)
            rel = os.path.relpath(full, src).replace("\\", "/")

            # Exclusões
            if any(fnmatch.fnmatch(rel, e) for e in excludes):
                continue

            # Tamanho
            try:
                size = os.path.getsize(full)
            except OSError as e:
                report.append({"path": rel, "status": "size_error", "error": str(e)})
                continue
            if size > max_bytes:
                report.append({
                    "path": rel,
                    "status": "skipped_too_large",
                    "size": size,
                    "max": max_bytes,
                })
                continue

            try:
                with open(full, "r", encoding="utf-8", errors="replace") as fh:
                    content = fh.read()
                scripts[rel] = content
                report.append({"path": rel, "status": "ok", "size": size})
            except Exception as e:
                scripts[rel] = f"# ERROR reading: {e}"
                report.append({"path": rel, "status": "read_error", "error": str(e)})

    return scripts, report


def render_python(scripts: dict[str, str]) -> str:
    """Devolve o literal Python que define EMBEDDED_SCRIPTS."""
    lines = ["EMBEDDED_SCRIPTS = {"]
    for k, v in scripts.items():
        # repr() faz escape de tudo (newlines, quotes, etc.) de forma segura
        lines.append(f"    {k!r}: {v!r},")
    lines.append("}")
    return "\n".join(lines) + "\n"


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Gera EMBEDDED_SCRIPTS a partir de uma pasta de scripts Python.",
    )
    p.add_argument("--src", help=f"Pasta raiz (default: {DEFAULT_SRC})")
    p.add_argument("--out", help=f"Ficheiro de saída (default: {DEFAULT_OUT})")
    p.add_argument(
        "--exclude", action="append", default=[],
        help="Padrão glob a excluir (pode repetir)",
    )
    p.add_argument(
        "--max-bytes", type=int, default=200 * 1024,
        help="Tamanho máximo por ficheiro (default 200 KB)",
    )
    p.add_argument("--dry-run", action="store_true", help="Não escreve nada")
    p.add_argument("--json", action="store_true", help="Saída como JSON em vez de Python")
    p.add_argument("--report", help="Ficheiro JSON com estatísticas")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])

    # Retrocompatibilidade: sem --src/--out, usa defaults antigos
    src = args.src or DEFAULT_SRC
    out = args.out or DEFAULT_OUT

    try:
        scripts, report = collect_scripts(
            src, excludes=args.exclude, max_bytes=args.max_bytes,
        )
    except FileNotFoundError as e:
        print(f"[generate_embedded] erro: {e}", file=sys.stderr)
        return 2

    if args.json:
        payload = json.dumps(scripts, indent=2, ensure_ascii=False)
        content = payload
    else:
        content = render_python(scripts)

    if args.dry_run:
        print(f"[dry-run] {len(scripts)} scripts, {len(content.encode('utf-8'))} bytes")
        print(f"[dry-run] destino: {out}")
    else:
        # Cria directório-pai se necessário
        parent = os.path.dirname(os.path.abspath(out))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(content)

    # Relatório de estatísticas
    errors = [r for r in report if r["status"] != "ok"]
    summary = {
        "src": os.path.abspath(src),
        "out": os.path.abspath(out),
        "scripts": len(scripts),
        "errors": len(errors),
        "report": report,
    }

    if args.report:
        rparent = os.path.dirname(os.path.abspath(args.report))
        if rparent:
            os.makedirs(rparent, exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, indent=2, ensure_ascii=False)

    print(f"[generate_embedded] scripts: {len(scripts)}  erros: {len(errors)}")
    if errors:
        print(f"[generate_embedded] ver detalhes em {args.report or 'stderr'}")
        for r in errors[:10]:
            print(f"  - {r['path']}: {r['status']} {r.get('error', '')}")
        if len(errors) > 10:
            print(f"  ... e mais {len(errors) - 10}")

    if not args.dry_run:
        print(f"[generate_embedded] escrito: {out}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
