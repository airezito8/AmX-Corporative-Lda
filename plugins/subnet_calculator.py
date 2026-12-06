"""Plugin Subnet Calculator — calculadora CIDR IPv4/IPv6."""
from __future__ import annotations

import json
import tkinter as tk
from tkinter import messagebox, scrolledtext, simpledialog

from tools_subnet_calc import analyze_subnet

PLUGIN = {
    "name": "Subnet Calculator",
    "description": "Calcula rede, broadcast, máscara e hosts utilizáveis para CIDR IPv4/IPv6.",
    "version": "1.0",
    "icon": "🌐",
}


def run(ctx):
    app = ctx.get("app")
    cidr = simpledialog.askstring(
        "Subnet Calculator",
        "Indica o bloco CIDR (ex: 192.168.1.0/24):",
        parent=app,
    )
    if not cidr:
        return "Cancelado."
    try:
        res = analyze_subnet(cidr)
    except ValueError as exc:
        messagebox.showerror("Subnet Calculator", str(exc), parent=app)
        return f"Erro: {exc}"

    win = tk.Toplevel(app)
    win.title(f"Subnet Calculator — {res['cidr']}")
    win.geometry("540x380")
    txt = scrolledtext.ScrolledText(win, wrap="word", font=("Consolas", 10))
    txt.pack(fill="both", expand=True, padx=10, pady=10)
    txt.insert("end", json.dumps(res, indent=2, ensure_ascii=False))
    txt.configure(state="disabled")
    return f"CIDR analisado: {res['cidr']}"
