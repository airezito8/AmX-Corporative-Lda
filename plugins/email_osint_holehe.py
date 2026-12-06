"""Plugin Email OSINT (estilo Holehe) — verifica serviços associados a um email."""
from __future__ import annotations

import json
import tkinter as tk
from tkinter import messagebox, scrolledtext, simpledialog

from tools_email_osint import check_email_osint

PLUGIN = {
    "name": "Email OSINT (Holehe)",
    "description": "Verifica Gravatar, GitHub, Keybase e domínio descartável para um email.",
    "version": "1.0",
    "icon": "📧",
}


def run(ctx):
    app = ctx.get("app")
    email = simpledialog.askstring("Email OSINT (Holehe)", "Indica o email a investigar:", parent=app)
    if not email:
        return "Cancelado."
    try:
        res = check_email_osint(email)
    except ValueError as exc:
        messagebox.showerror("Email OSINT", str(exc), parent=app)
        return f"Erro: {exc}"

    win = tk.Toplevel(app)
    win.title(f"Email OSINT — {res['email']}")
    win.geometry("620x400")
    win.configure(bg="#0b1220")

    tk.Label(win, text=f"📧 EMAIL OSINT — {res['email']}", bg="#0b1220", fg="#38bdf8", font=("Consolas", 11, "bold")).pack(anchor="w", padx=12, pady=(10, 4))
    txt = scrolledtext.ScrolledText(win, wrap="word", font=("Consolas", 10), bg="#111a2e", fg="#e2e8f0", relief="flat")
    txt.pack(fill="both", expand=True, padx=12, pady=(0, 12))
    txt.insert("end", json.dumps(res, indent=2, ensure_ascii=False))
    txt.configure(state="disabled")
    return f"Email OSINT concluído ({res['found_count']} encontrados)."
