"""Plugin Hash Toolkit — identifica e gera hashes (MD5, SHA-1, SHA-256, SHA-512, BLAKE2b)."""
from __future__ import annotations

import json
import tkinter as tk
from tkinter import scrolledtext, simpledialog

from tools_hash_ident import compute_hashes, identify_hash

PLUGIN = {
    "name": "Hash Toolkit",
    "description": "Identifica algoritmos de hash ou gera digests para texto.",
    "version": "1.0",
    "icon": "#️⃣",
}


def run(ctx):
    app = ctx.get("app")
    value = simpledialog.askstring(
        "Hash Toolkit",
        "Insere um hash para identificar ou texto para gerar digests:",
        parent=app,
    )
    if value is None or value == "":
        return "Cancelado."

    detected = identify_hash(value)
    digests = compute_hashes(value)
    output = {
        "entrada": value,
        "possiveis_algoritmos": detected if detected else ["Texto simples / desconhecido"],
        "digests_gerados": digests,
    }

    win = tk.Toplevel(app)
    win.title("Hash Toolkit — Resultado")
    win.geometry("620x400")
    txt = scrolledtext.ScrolledText(win, wrap="word", font=("Consolas", 10))
    txt.pack(fill="both", expand=True, padx=10, pady=10)
    txt.insert("end", json.dumps(output, indent=2, ensure_ascii=False))
    txt.configure(state="disabled")
    return "Hash Toolkit executado."
