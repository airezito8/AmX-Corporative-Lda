"""Plugin Encoder/Decoder — Base64, Base32, Hex, URL e ROT13 com tema escuro."""
from __future__ import annotations

import json
import tkinter as tk
from tkinter import scrolledtext, simpledialog

from tools_encoder import encode_all

PLUGIN = {
    "name": "Encoder / Decoder",
    "description": "Codifica texto em Base64, Base32, Hex, URL e ROT13.",
    "version": "1.0",
    "icon": "🧬",
}


def run(ctx):
    app = ctx.get("app")
    text = simpledialog.askstring("Encoder / Decoder", "Texto a codificar:", parent=app)
    if text is None or text == "":
        return "Cancelado."

    res = encode_all(text)
    win = tk.Toplevel(app)
    win.title("Encoder / Decoder — Resultado")
    win.geometry("640x420")
    win.configure(bg="#0b1220")

    hdr = tk.Label(win, text="🧬 ENCODER / DECODER AMX", bg="#0b1220", fg="#38bdf8", font=("Consolas", 11, "bold"))
    hdr.pack(anchor="w", padx=12, pady=(10, 4))

    txt = scrolledtext.ScrolledText(win, wrap="word", font=("Consolas", 10), bg="#111a2e", fg="#e2e8f0", insertbackground="#38bdf8", relief="flat")
    txt.pack(fill="both", expand=True, padx=12, pady=(0, 12))
    txt.insert("end", json.dumps(res, indent=2, ensure_ascii=False))
    txt.configure(state="disabled")
    return "Texto codificado."
