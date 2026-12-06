"""airproviders.py — Provedores de IA: gateway local, providers custom e opencode.

Guarda em ``app_config['providers']`` (ui_config.json) o gateway local
compatível com OpenAI (base URL única + chave), os providers custom
(nome, base URL, modelo e chave) e o caminho do opencode.json.
"""
from __future__ import annotations

import os
from typing import Any

DEFAULT_GATEWAY = "http://127.0.0.1:1234/v1"


def default_opencode_config() -> str:
    """Caminho habitual do opencode.json em Windows ou Unix."""
    base = os.environ.get("APPDATA") if os.name == "nt" else None
    if base:
        return os.path.join(base, "opencode", "opencode.json")
    return os.path.join(os.path.expanduser("~"), ".config", "opencode", "opencode.json")


DEFAULT_PROVIDERS: dict[str, Any] = {
    "gateway": DEFAULT_GATEWAY,
    "api_key": "",
    "opencode_config": "",
    "custom": [],
}


def _clean_provider(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    base_url = str(value.get("base_url") or "").strip()
    if not base_url:
        return None
    name = str(value.get("name") or "").strip() or base_url
    return {
        "name": name,
        "base_url": base_url,
        "model": str(value.get("model") or "").strip(),
        "api_key": str(value.get("api_key") or "").strip(),
    }


def normalize(value: Any) -> dict[str, Any]:
    """Devolve a secção ``providers`` completa e com tipos corrigidos."""
    source = value if isinstance(value, dict) else {}
    raw = source.get("custom")
    custom = [p for p in (_clean_provider(item) for item in raw) if p] if isinstance(raw, list) else []
    return {
        "gateway": str(source.get("gateway") or "").strip() or DEFAULT_GATEWAY,
        "api_key": str(source.get("api_key") or "").strip(),
        "opencode_config": str(source.get("opencode_config") or "").strip(),
        "custom": custom,
    }


def providers(value: Any) -> list[dict[str, Any]]:
    """Providers custom configurados."""
    return normalize(value)["custom"]


def add_provider(value: Any, name: str, base_url: str, model: str = "", api_key: str = "") -> dict[str, Any]:
    """Adiciona um provider custom e devolve a secção normalizada."""
    data = normalize(value)
    entry = _clean_provider({"name": name, "base_url": base_url, "model": model, "api_key": api_key})
    if entry:
        data["custom"].append(entry)
    return data


def remove_provider(value: Any, index: int) -> dict[str, Any]:
    """Remove o provider ``index`` e devolve a secção normalizada."""
    data = normalize(value)
    if 0 <= index < len(data["custom"]):
        data["custom"].pop(index)
    return data


def connected(value: Any) -> list[dict[str, str]]:
    """Lista os provedores prontos a usar: gateway local + custom."""
    data = normalize(value)
    result = [{"kind": "gateway", "name": "Gateway local", "base_url": data["gateway"]}]
    for item in data["custom"]:
        result.append({"kind": "custom", "name": item["name"], "base_url": item["base_url"]})
    return result


def is_configured(value: Any) -> bool:
    """True quando há uma base URL de gateway válida (http/https)."""
    gateway = normalize(value)["gateway"]
    return gateway.startswith(("http://", "https://"))
