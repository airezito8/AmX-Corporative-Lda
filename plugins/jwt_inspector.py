"""Plugin JWT Inspector — descodifica e valida tokens JWT."""
from __future__ import annotations

import json
import tkinter as tk
from tkinter import messagebox, scrolledtext, simpledialog

from tools_jwt_inspector import inspect_jwt

PLUGIN = {
    "name": "JWT Inspector",
    "description": "Descodifica header/payload JWT, verifica expiração e assinatura HMAC.",
    "version": "1.0",
    "icon": "🔑",
}


def run(ctx):
    app = ctx.get("app")
    token = simpledialog.askstring("JWT Inspector", "Cola o token JWT:", parent=app)
    if not token:
        return "Cancelado."
    secret = simpledialog.askstring(
        "JWT Inspector",
        "Segredo HMAC (opcional, deixa vazio para só descodificar):",
        parent=app,
    )
    try:
        res = inspect_jwt(token, secret=secret or None)
    except ValueError as exc:
        messagebox.showerror("JWT Inspector", str(exc), parent=app)
        return f"Erro: {exc}"

    win = tk.Toplevel(app)
    win.title("JWT Inspector — Resultado")
    win.geometry("620x460")
    txt = scrolledtext.ScrolledText(win, wrap="word", font=("Consolas", 10))
    txt.pack(fill="both", expand=True, padx=10, pady=10)
    txt.insert("end", json.dumps(res, indent=2, ensure_ascii=False))
    txt.configure(state="disabled")
    return "JWT inspecionado."
