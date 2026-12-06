"""Cópias isoladas e testáveis das funções puras do Versionv3.py.

Estas funções são cópias fiéis (com comentários em inglês) das equivalentes
no entry-point principal, mas sem dependências de Tkinter, threading ou
constantes globais. Servem apenas para validar a lógica nos testes.

Se as funções no Versionv3.py mudarem, este ficheiro tem de ser actualizado
manualmente — mas isso também força uma revisão consciente, que é o ponto.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any, Optional


# ── base64 url-safe (RFC 7515) ────────────────────────────────────────


def b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64url_decode(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


# ── JWT HS256 ──────────────────────────────────────────────────────────


JWT_TTL_HOURS = 24


def jwt_encode(payload: dict, secret: str, ttl_hours: float = JWT_TTL_HOURS) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    body = dict(payload)
    now = int(time.time())
    body.setdefault("iat", now)
    body.setdefault("exp", now + int(ttl_hours * 3600))
    body.setdefault("iss", "AMX-CORPORATIVE")

    h = b64url_encode(json.dumps(header, separators=(",", ":")).encode())
    p = b64url_encode(json.dumps(body, separators=(",", ":")).encode())
    sig = hmac.new(
        secret.encode("utf-8"),
        (h + "." + p).encode("ascii"),
        hashlib.sha256,
    ).digest()
    return h + "." + p + "." + b64url_encode(sig)


def jwt_decode(token: str, secret: str, verify_exp: bool = True) -> Optional[dict]:
    if not isinstance(token, str):
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    h, p, s = parts
    try:
        header = json.loads(b64url_decode(h).decode("utf-8"))
    except Exception:
        return None
    if not isinstance(header, dict) or header.get("alg") != "HS256":
        return None
    if header.get("typ") not in (None, "JWT"):
        return None

    expect = b64url_encode(
        hmac.new(
            secret.encode("utf-8"),
            (h + "." + p).encode("ascii"),
            hashlib.sha256,
        ).digest()
    )
    if not hmac.compare_digest(expect, s):
        return None

    try:
        payload = json.loads(b64url_decode(p).decode("utf-8"))
    except Exception:
        return None
    if not isinstance(payload, dict):
        return None

    if verify_exp and int(payload.get("exp", 0)) < int(time.time()):
        return None
    return payload


def new_jwt_secret() -> str:
    """Equivalente a secrets.token_hex(32): 64 caracteres hex."""
    return secrets.token_hex(32)


# ── Passwords: PBKDF2-HMAC-SHA256 ──────────────────────────────────────


PBKDF2_ITERATIONS = 100_000


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    if salt is None:
        salt = os.urandom(16)
    h = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt, PBKDF2_ITERATIONS
    )
    return f"{salt.hex()}${h.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, hash_hex = stored.split("$", 1)
        salt = bytes.fromhex(salt_hex)
    except ValueError:
        return False
    expected = hash_password(password, salt)
    return hmac.compare_digest(expected, stored)


# ── IO atómico (cópia simplificada) ───────────────────────────────────


def load_json(path: str, default: Any = None) -> Any:
    if default is None:
        default = []
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        return default


def save_json(path: str, data: Any) -> None:
    """Escrita atómica: cria directórios pai, escreve .tmp, depois rename."""
    texto = json.dumps(data, indent=2, ensure_ascii=False)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(texto)
    os.replace(tmp, path)


# ── Parsers simples usados pela app ───────────────────────────────────


def safe_numero(valor) -> float:
    """Coerce seguro para número; devolve 0.0 em vez de explodir."""
    if valor is None:
        return 0.0
    if isinstance(valor, (int, float)):
        return float(valor)
    if isinstance(valor, str):
        s = valor.strip().replace(" ", "").replace(",", ".")
        try:
            return float(s)
        except ValueError:
            return 0.0
    return 0.0


def normalize_iptv_entry(entry: dict) -> dict:
    """Extrai os campos canónicos de uma entrada M3U/JSON da iptv.json.

    Aceita várias formas (algumas fontes usam 'title', outras 'name',
    'tvg-name' ou 'display-name') e devolve sempre o mesmo schema.
    """
    name = (
        entry.get("name")
        or entry.get("title")
        or entry.get("tvg-name")
        or entry.get("display-name")
        or ""
    )
    url = entry.get("url") or entry.get("link") or entry.get("src") or ""
    group = (
        entry.get("group")
        or entry.get("category")
        or entry.get("group-title")
        or "Geral"
    )
    logo = entry.get("logo") or entry.get("tvg-logo") or ""
    return {
        "name": str(name).strip(),
        "url": str(url).strip(),
        "group": str(group).strip() or "Geral",
        "logo": str(logo).strip(),
    }
