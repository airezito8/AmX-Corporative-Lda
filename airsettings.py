"""airsettings.py — Definições de sistema: Big Picture, integrações, notificações,
fontes de transferência e idioma da aplicação.
"""
from __future__ import annotations

import os
from typing import Any

import airservers

LANGUAGES: dict[str, str] = {
    "pt": "Português",
    "en": "English",
    "es": "Español",
    "fr": "Français",
}

DEFAULT_SETTINGS: dict[str, Any] = {
    "language": "pt",
    "big_picture": {"enabled": False, "fullscreen": True},
    "integrations": {"discord": True, "games": True, "emulation": True, "updates": True},
    "notifications": {"enabled": True, "login": True, "sound": False, "badge": True},
    "transfer": {
        "download_dir": "",
        "use_updates": True,
        "use_games": True,
        "use_emulation": True,
    },
    "server": {"mode": "normal", "shell": "auto", "active": 0, "servers": []},
}

_BOOL_FIELDS = {
    "big_picture": ("enabled", "fullscreen"),
    "integrations": ("discord", "games", "emulation", "updates"),
    "notifications": ("enabled", "login", "sound", "badge"),
    "transfer": ("use_updates", "use_games", "use_emulation"),
}


def _merge_section(default: dict, value: Any) -> dict:
    merged = dict(default)
    if isinstance(value, dict):
        for key in default:
            if key in value:
                merged[key] = value[key]
    return merged


def normalize_app_config(app_config: Any) -> dict[str, Any]:
    """Devolve um app_config completo, com tipos corrigidos e valores por defeito."""
    source = app_config if isinstance(app_config, dict) else {}
    result = dict(source)

    language = str(source.get("language") or "pt").strip().lower()
    result["language"] = language if language in LANGUAGES else "pt"

    for section, defaults in DEFAULT_SETTINGS.items():
        if section == "language":
            continue
        if section == "server":
            result["server"] = airservers.normalize(source.get("server"))
            continue
        merged = _merge_section(defaults, source.get(section))
        if section in _BOOL_FIELDS:
            for field in _BOOL_FIELDS[section]:
                merged[field] = bool(merged.get(field, defaults.get(field, False)))
        if section == "transfer":
            merged["download_dir"] = str(merged.get("download_dir") or "").strip()
        result[section] = merged

    return result


def section(app_config: Any, name: str) -> dict[str, Any]:
    """Devolve uma secção já normalizada de app_config."""
    normalized = normalize_app_config(app_config)
    value = normalized.get(name)
    return value if isinstance(value, dict) else {}


def language(app_config: Any) -> str:
    """Código do idioma da aplicação (pt/en/es/fr)."""
    return normalize_app_config(app_config)["language"]


def big_picture(app_config: Any) -> dict[str, Any]:
    return section(app_config, "big_picture")


def transfer_sources(app_config: Any) -> list[str]:
    """Lista as fontes de transferência ativas."""
    data = section(app_config, "transfer")
    return [name for name in ("updates", "games", "emulation") if data.get(f"use_{name}")]


def download_dir(app_config: Any, base_dir: str) -> str:
    """Pasta de downloads configurada ou ``<base_dir>/downloads``."""
    custom = str(section(app_config, "transfer").get("download_dir") or "").strip()
    return custom or os.path.join(base_dir, "downloads")


def server_settings(app_config: Any) -> dict[str, Any]:
    """Modo de ligação, shell do terminal e servidores configurados."""
    return section(app_config, "server")


def notifications_enabled(app_config: Any, kind: str = "enabled") -> bool:
    """Verifica se as notificações (e um tipo específico) estão ativas."""
    data = section(app_config, "notifications")
    if not data.get("enabled", True):
        return False
    return bool(data.get(kind, True))
