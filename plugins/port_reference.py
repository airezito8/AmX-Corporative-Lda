"""Plugin Port Reference — consulta rápida de portas TCP/UDP e risco."""
from __future__ import annotations

import json
import tkinter as tk
from tkinter import messagebox, scrolledtext, simpledialog

from tools_port_ref import lookup_port

PLUGIN = {
    "name": "Port Reference",
    "description": "Consulta serviço, protocolo e risco de portas TCP/UDP.",
    "version": "1.0",
    "icon": "🔌",
}


def run(ctx):
    app = ctx.get("app")
    port_str = simpledialog.askstring("Port Reference", "Número da porta (ex: 22, 443, 3389, 9050):", parent=app)
    if not port_str:
        return "Cancelado."
    try:
        res = lookup_port(int(port_str.strip()))
    except ValueError as exc:
        messagebox.showerror("Port Reference", str(exc), parent=app)
        return f"Erro: {exc}"

    win = tk.Toplevel(app)
    win.title(f"Port Reference — {res['port']}")
    win.geometry("540x320")
    win.configure(bg="#0b1220")

    hdr = tk.Label(win, text=f"🔌 PORTA {res['port']} — {res['service']}", bg="#0b1220", fg="#38bdf8", font=("Consolas", 11, "bold"))
    hdr.pack(anchor="w", padx=12, pady=(10, 4))

    txt = scrolledtext.ScrolledText(win, wrap="word", font=("Consolas", 10), bg="#111a2e", fg="#e2e8f0", relief="flat")
    txt.pack(fill="both", expand=True, padx=12, pady=(0, 12))
    txt.insert("end", json.dumps(res, indent=2, ensure_ascii=False))
    txt.configure(state="disabled")
    return f"Porta {res['port']} consultada."
