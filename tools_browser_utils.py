"""tools_browser_utils.py — Utilitários para a categoria Navegador (URLs, User-Agents e cabeçalhos)."""
from __future__ import annotations

from typing import Any

USER_AGENT_PRESETS: dict[str, str] = {
    "Tor Browser (Windows)": "Mozilla/5.0 (Windows NT 10.0; rv:128.0) Gecko/20100101 Firefox/128.0",
    "Chrome Desktop": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Firefox Desktop": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mobile Android": "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
}


def normalize_nav_url(raw_url: str) -> str:
    """Normaliza um URL introduzido pelo utilizador (adiciona http:// para .onion ou https:// para clearweb)."""
    url = (raw_url or "").strip()
    if not url:
        return ""
    lower = url.lower()
    if lower.startswith(("http://", "https://", "about:", "file://")):
        return url
    host_part = url.split("/", 1)[0].split(":", 1)[0].lower()
    if host_part.endswith(".onion") or host_part in ("localhost", "127.0.0.1"):
        return f"http://{url}"
    return f"https://{url}"


def inspect_security_headers(headers: dict[str, str] | None) -> dict[str, Any]:
    """Analisa cabeçalhos HTTP de segurança e devolve pontuação (0-100), nota e recomendações."""
    norm = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
    checks = [
        ("strict-transport-security", 25, "HSTS ativo"),
        ("content-security-policy", 25, "CSP configurada"),
        ("x-frame-options", 15, "Proteção contra Clickjacking (X-Frame-Options)"),
        ("x-content-type-options", 15, "Proteção MIME-sniffing (nosniff)"),
        ("referrer-policy", 10, "Referrer-Policy definida"),
        ("permissions-policy", 10, "Permissions-Policy definida"),
    ]
    score = 0
    present: list[str] = []
    missing: list[str] = []
    for key, weight, label in checks:
        if key in norm and norm[key].strip():
            score += weight
            present.append(f"{label}: {norm[key].strip()}")
        else:
            missing.append(f"Em falta: {key}")

    if score >= 90:
        grade = "A+"
    elif score >= 75:
        grade = "A"
    elif score >= 55:
        grade = "B"
    elif score >= 35:
        grade = "C"
    elif score >= 15:
        grade = "D"
    else:
        grade = "F"

    return {
        "score": score,
        "grade": grade,
        "present": present,
        "missing": missing,
        "server": norm.get("server", "—"),
    }
