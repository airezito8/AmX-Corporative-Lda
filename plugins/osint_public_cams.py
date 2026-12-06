"""Plugin Câmaras Públicas & OSINT Público — fontes e dorks OSINT."""
from __future__ import annotations

import tkinter as tk
import webbrowser
from tkinter import simpledialog

from tools_osint_public import build_osint_dorks, list_public_sources

PLUGIN = {
    "name": "Câmaras & Info Pública OSINT",
    "description": "Diretório de câmaras públicas, registos públicos e gerador de dorks OSINT.",
    "version": "1.0",
    "icon": "📷",
}


def run(ctx):
    app = ctx.get("app")
    target = simpledialog.askstring(
        "OSINT Público & Câmaras",
        "Alvo/domínio/cidade para dorks (ou deixa vazio para abrir diretório):",
        parent=app,
    )

    win = tk.Toplevel(app)
    win.title("Câmaras Públicas & Info Pública OSINT")
    win.geometry("640x480")
    win.configure(bg="#0b1220")

    tk.Label(win, text="📷 CÂMARAS PÚBLICAS & FONTES OSINT", bg="#0b1220", fg="#38bdf8", font=("Consolas", 11, "bold")).pack(anchor="w", padx=12, pady=(10, 6))

    sources = list_public_sources()
    for section_title, items in (("Câmaras Públicas", sources["cameras"]), ("Informações Públicas", sources["public_info"])):
        tk.Label(win, text=section_title, bg="#0b1220", fg="#94a3b8", font=("Consolas", 9, "bold")).pack(anchor="w", padx=12, pady=(6, 2))
        for item in items:
            btn = tk.Button(
                win,
                text=f"🌐 {item['name']} [{item['category']}]",
                command=lambda u=item["url"]: webbrowser.open(u),
                bg="#111a2e",
                fg="#e2e8f0",
                relief="flat",
                anchor="w",
                padx=10,
            )
            btn.pack(fill="x", padx=14, pady=2)

    if target and target.strip():
        tk.Label(win, text=f"Dorks para: {target.strip()}", bg="#0b1220", fg="#38bdf8", font=("Consolas", 9, "bold")).pack(anchor="w", padx=12, pady=(10, 2))
        for name, url in build_osint_dorks(target).items():
            btn = tk.Button(
                win,
                text=f"🔎 {name}",
                command=lambda u=url: webbrowser.open(u),
                bg="#162238",
                fg="#38bdf8",
                relief="flat",
                anchor="w",
                padx=10,
            )
            btn.pack(fill="x", padx=14, pady=2)

    return "Diretório OSINT aberto."
