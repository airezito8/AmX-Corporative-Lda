"""airtheme.py — Temas visuais para a app AmX.

A app usa cores hex em widgets Tk/Canvas/Text. Este módulo resolve uma
paleta, constrói um mapa de substituição e recoloriza a árvore de widgets
em tempo real (sem reiniciar).
"""
from __future__ import annotations

import re
import tkinter as tk
from tkinter import ttk

KEYS = (
    "BG", "PANEL_BG", "SIDEBAR_BG", "ACCENT", "ACCENT_DIM",
    "TEXT", "TEXT_DIM", "BTN_BG", "BTN_BG_HOVER",
)

DARK = {
    "BG": "#05080d", "PANEL_BG": "#0b0f16", "SIDEBAR_BG": "#060a10",
    "ACCENT": "#00e5ff", "ACCENT_DIM": "#0a2e36", "TEXT": "#d8f8ff",
    "TEXT_DIM": "#5e7a85", "BTN_BG": "#0e1620", "BTN_BG_HOVER": "#162230",
}

PALETTES = {
    "dark": DARK,
    "darker": {
        "BG": "#020407", "PANEL_BG": "#070b10", "SIDEBAR_BG": "#03060a",
        "ACCENT": "#00e5ff", "ACCENT_DIM": "#0a2e36", "TEXT": "#e6f7ff",
        "TEXT_DIM": "#6a8792", "BTN_BG": "#0a121a", "BTN_BG_HOVER": "#121e2a",
    },
    "blue_dark": {
        "BG": "#030814", "PANEL_BG": "#071326", "SIDEBAR_BG": "#020a18",
        "ACCENT": "#4da6ff", "ACCENT_DIM": "#0b2a4a", "TEXT": "#dcefff",
        "TEXT_DIM": "#6f8fae", "BTN_BG": "#0a1a30", "BTN_BG_HOVER": "#122844",
    },
    "green_dark": {
        "BG": "#030a06", "PANEL_BG": "#07130b", "SIDEBAR_BG": "#020804",
        "ACCENT": "#00ff88", "ACCENT_DIM": "#0a2e1c", "TEXT": "#dcffe9",
        "TEXT_DIM": "#6f9a7f", "BTN_BG": "#0a1a10", "BTN_BG_HOVER": "#12281a",
    },
    "light": {
        "BG": "#f4f7fa", "PANEL_BG": "#ffffff", "SIDEBAR_BG": "#e7edf3",
        "ACCENT": "#0077b6", "ACCENT_DIM": "#cfe6f3", "TEXT": "#17232e",
        "TEXT_DIM": "#5b6b78", "BTN_BG": "#e3eaf1", "BTN_BG_HOVER": "#d2dde8",
    },
    "glass": {
        "BG": "#071018", "PANEL_BG": "#0c1b26", "SIDEBAR_BG": "#08141d",
        "ACCENT": "#7cf5d4", "ACCENT_DIM": "#123c3a", "TEXT": "#e9fffb",
        "TEXT_DIM": "#86aaa8", "BTN_BG": "#102230", "BTN_BG_HOVER": "#173244",
    },
}

# Cores soltas usadas em painéis/cartões da app.
EXTRA = {
    "#0a121a": "PANEL_BG", "#0a1420": "PANEL_BG", "#0d1520": "PANEL_BG",
    "#0a1118": "PANEL_BG", "#080c14": "PANEL_BG", "#0d1620": "PANEL_BG",
    "#071019": "PANEL_BG", "#0a0e14": "PANEL_BG", "#111827": "PANEL_BG",
    "#121a24": "PANEL_BG", "#0a1f15": "PANEL_BG", "#1a150a": "PANEL_BG",
    "#1a0a0f": "PANEL_BG", "#2a0f17": "PANEL_BG", "#3a1620": "PANEL_BG",
    "#2a3b42": "TEXT_DIM",
}

# Cores semânticas mais escuras para fundos claros.
LIGHT_SEMANTICS = {
    "#00ff88": "#0b8a57", "#7ef9c0": "#0b8a57", "#aaffaa": "#2e7d32",
    "#4dff88": "#1b8a4b", "#88ffcc": "#00796b",
    "#ffb700": "#a86500", "#ffcc4d": "#a86500",
    "#ff3b5c": "#c62839", "#ff5c8a": "#c2185b", "#ff6b35": "#c2410c",
    "#ff6b6b": "#c62828", "#9d4edd": "#6d28d9", "#4da6ff": "#1565c0",
    "#cc88ff": "#7b1fa2",
}

_FG_OPTIONS = {
    "foreground", "activeforeground", "selectforeground",
    "disabledforeground", "insertbackground",
}

_current = {"palette": dict(DARK), "mapping": {}}


def _valid_hex(value: str) -> bool:
    return bool(re.fullmatch(r"#[0-9a-fA-F]{6}", value or ""))


def blend(fg: str, bg: str, amount: float) -> str:
    """Mistura fg com bg; amount=0 devolve fg, amount=1 devolve bg."""
    amount = max(0.0, min(1.0, amount))
    a = [int(fg[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(bg[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(a, b))


def resolve(name: str, accent: str | None = None) -> dict:
    """Devolve a paleta pedida, opcionalmente com um accent personalizado."""
    key = (name or "dark").strip().lower()
    pal = dict(PALETTES.get(key, DARK))
    if accent and _valid_hex(accent):
        use = accent.lower()
        # Ciano puro não tem contraste suficiente no tema claro.
        if key == "light" and use in ("#00e5ff", "#00ffff", "#ffffff"):
            use = PALETTES["light"]["ACCENT"]
        pal["ACCENT"] = use
        pal["ACCENT_DIM"] = blend(use, pal["PANEL_BG"], 0.80 if key == "light" else 0.82)
    return pal


def _is_light(pal: dict) -> bool:
    return pal["BG"].lower() == PALETTES["light"]["BG"]


def build_mapping(pal: dict) -> dict:
    """Mapa cor-antiga -> cor-nova para todas as paletas conhecidas."""
    mapping: dict[str, str] = {}
    for palette in PALETTES.values():
        for k in KEYS:
            mapping.setdefault(palette[k].lower(), pal[k])
    for old, key in EXTRA.items():
        mapping[old] = pal[key]
    if _is_light(pal):
        mapping.update(LIGHT_SEMANTICS)
    # O accent escolhido pelo utilizador tem prioridade sobre tons fixos.
    for key in ("ACCENT", "ACCENT_DIM"):
        mapping[pal[key].lower()] = pal[key]
    return mapping


def set_current(pal: dict) -> None:
    old = _current.get("palette") or {}
    mapping = build_mapping(pal)
    # A paleta atual pode ter um accent personalizado; os tons derivados
    # (ex.: ACCENT_DIM claro) não existem nas paletas fixas.
    for key in KEYS:
        previous = old.get(key)
        if previous:
            mapping[previous.lower()] = pal[key]
    _current["palette"] = dict(pal)
    _current["mapping"] = mapping


def get_mapping() -> dict:
    return _current["mapping"]


def apply_styles(root, pal: dict) -> None:
    """Ajusta os estilos ttk (Notebook/Combobox/Treeview) à paleta."""
    try:
        style = ttk.Style(root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TNotebook", background=pal["BG"], borderwidth=0)
        style.configure("TNotebook.Tab", background=pal["BTN_BG"],
                        foreground=pal["TEXT"], padding=(10, 4))
        style.map("TNotebook.Tab",
                  background=[("selected", pal["ACCENT_DIM"])],
                  foreground=[("selected", pal["ACCENT"])])
        style.configure("TFrame", background=pal["BG"])
        style.configure("TLabel", background=pal["BG"], foreground=pal["TEXT"])
        style.configure("TCombobox", fieldbackground=pal["PANEL_BG"],
                        background=pal["BTN_BG"], foreground=pal["TEXT"])
        style.map("TCombobox", fieldbackground=[("readonly", pal["PANEL_BG"])],
                  foreground=[("readonly", pal["TEXT"])])
        style.configure("Treeview", background=pal["PANEL_BG"],
                        fieldbackground=pal["PANEL_BG"], foreground=pal["TEXT"])
        style.configure("Treeview.Heading", background=pal["BTN_BG"],
                        foreground=pal["ACCENT"])
    except Exception:
        pass


_COLOR_OPTIONS = (
    "background", "foreground", "activebackground", "activeforeground",
    "selectbackground", "selectforeground", "insertbackground",
    "highlightbackground", "highlightcolor", "disabledforeground",
    "readonlybackground", "selectcolor", "inactiveselectbackground",
    "troughcolor",
)


def _new_color(value, mapping: dict, option: str | None = None):
    if not isinstance(value, str) or not value.startswith("#") or len(value) != 7:
        return None
    new = mapping.get(value.lower())
    if new is None and option in _FG_OPTIONS and value.lower() == "#ffffff":
        if _is_light(_current["palette"]):
            return _current["palette"]["TEXT"]
    return new


def apply_tree(widget, mapping: dict | None = None) -> None:
    """Recolore recursivamente widgets, Canvas e tags de Text."""
    if mapping is None:
        mapping = _current["mapping"]
    try:
        if not isinstance(widget, ttk.Widget):
            options = {}
            for opt in _COLOR_OPTIONS:
                try:
                    value = widget.cget(opt)
                except tk.TclError:
                    continue
                new = _new_color(value, mapping, opt)
                if new:
                    options[opt] = new
            if options:
                widget.configure(**options)
    except Exception:
        pass

    try:
        if isinstance(widget, tk.Canvas):
            for item in widget.find_all():
                opts = {}
                for opt in ("fill", "outline", "activefill", "activeoutline",
                            "disabledfill", "disabledoutline"):
                    try:
                        new = _new_color(widget.itemcget(item, opt), mapping, opt)
                    except tk.TclError:
                        continue
                    if new:
                        opts[opt] = new
                if opts:
                    widget.itemconfigure(item, **opts)
    except Exception:
        pass

    try:
        if isinstance(widget, tk.Text):
            for tag in widget.tag_names():
                opts = {}
                for opt in ("foreground", "background", "selectforeground",
                            "selectbackground"):
                    try:
                        new = _new_color(widget.tag_cget(tag, opt), mapping, opt)
                    except tk.TclError:
                        continue
                    if new:
                        opts[opt] = new
                if opts:
                    widget.tag_configure(tag, **opts)
    except Exception:
        pass

    try:
        for child in widget.winfo_children():
            apply_tree(child, mapping)
    except Exception:
        pass


def apply(root, pal: dict) -> None:
    set_current(pal)
    apply_tree(root)
    apply_styles(root, pal)
