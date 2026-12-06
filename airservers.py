"""airservers.py — Gestão de conexões de servidor e shell do terminal.

Guarda o modo de ligação (Normal ou SSH), o shell do terminal
(Automático, PowerShell, Bash ou CMD) e a lista de servidores na secção
``server`` de ``app_config`` (ui_config.json).
"""
from __future__ import annotations

import os
from typing import Any

SHELLS: dict[str, str] = {
    "auto": "Automático",
    "powershell": "PowerShell",
    "bash": "Bash",
    "cmd": "CMD",
}

MODES: dict[str, str] = {
    "normal": "Normal",
    "ssh": "SSH",
}

DEFAULT_SERVER: dict[str, Any] = {
    "mode": "normal",
    "shell": "auto",
    "active": 0,
    "servers": [],
}


def _clean_server(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    host = str(value.get("host") or "").strip()
    if not host:
        return None
    name = str(value.get("name") or "").strip() or host
    try:
        port = int(value.get("port") or 22)
    except (TypeError, ValueError):
        port = 22
    shell = str(value.get("shell") or "auto").strip().lower()
    return {
        "name": name,
        "host": host,
        "port": port if 0 < port < 65536 else 22,
        "user": str(value.get("user") or "").strip(),
        "shell": shell if shell in SHELLS else "auto",
    }


def normalize(value: Any) -> dict[str, Any]:
    """Devolve a secção ``server`` completa, com tipos corrigidos."""
    source = value if isinstance(value, dict) else {}
    mode = str(source.get("mode") or "normal").strip().lower()
    shell = str(source.get("shell") or "auto").strip().lower()
    raw = source.get("servers")
    servers = [s for s in (_clean_server(item) for item in raw) if s] if isinstance(raw, list) else []
    try:
        active = int(source.get("active") or 0)
    except (TypeError, ValueError):
        active = 0
    if servers:
        active = min(max(active, 0), len(servers) - 1)
    else:
        active = 0
    return {
        "mode": mode if mode in MODES else "normal",
        "shell": shell if shell in SHELLS else "auto",
        "active": active,
        "servers": servers,
    }


def servers(value: Any) -> list[dict[str, Any]]:
    """Lista de servidores configurados."""
    return normalize(value)["servers"]


def add_server(value: Any, name: str, host: str, port: int = 22, user: str = "", shell: str = "") -> dict[str, Any]:
    """Adiciona um servidor e devolve a secção normalizada."""
    data = normalize(value)
    entry = _clean_server({"name": name, "host": host, "port": port, "user": user, "shell": shell or data["shell"]})
    if entry:
        data["servers"].append(entry)
        data["active"] = len(data["servers"]) - 1
    return data


def remove_server(value: Any, index: int) -> dict[str, Any]:
    """Remove o servidor ``index`` e devolve a secção normalizada."""
    data = normalize(value)
    if 0 <= index < len(data["servers"]):
        data["servers"].pop(index)
    return normalize(data)


def active_server(value: Any) -> dict[str, Any] | None:
    """Servidor atualmente selecionado, ou ``None``."""
    data = normalize(value)
    if not data["servers"]:
        return None
    return data["servers"][data["active"]]


def resolve_shell(shell: str, os_name: str | None = None) -> str:
    """Resolve o shell efetivo; ``auto`` escolhe PowerShell no Windows e Bash fora."""
    name = str(shell or "auto").strip().lower()
    if name in ("powershell", "bash", "cmd"):
        return name
    return "powershell" if (os_name or os.name) == "nt" else "bash"


def shell_argv(shell: str, command: str, os_name: str | None = None) -> list[str]:
    """Argumentos para correr ``command`` no shell pedido."""
    chosen = resolve_shell(shell, os_name)
    if chosen == "powershell":
        return ["powershell.exe", "-NoProfile", "-Command", command]
    if chosen == "cmd":
        return ["cmd.exe", "/c", command]
    return ["bash", "-lc", command]
