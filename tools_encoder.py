"""tools_encoder.py — Codificador/Descodificador (Base64, Hex, URL, ROT13) sem dependências."""
from __future__ import annotations

import base64
import codecs
import urllib.parse


def encode_all(text: str) -> dict[str, str]:
    """Codifica texto em Base64, Base32, Hex, URL-encode e ROT13."""
    raw = text or ""
    data = raw.encode("utf-8")
    return {
        "base64": base64.b64encode(data).decode("ascii"),
        "base32": base64.b32encode(data).decode("ascii"),
        "hex": data.hex(),
        "url": urllib.parse.quote(raw, safe=""),
        "rot13": codecs.encode(raw, "rot_13"),
    }


def decode_value(value: str, mode: str) -> str:
    """Descodifica um valor segundo o modo indicado (base64, base32, hex, url, rot13)."""
    raw = (value or "").strip()
    m = (mode or "").strip().lower()
    if m == "base64":
        return base64.b64decode(raw.encode("ascii")).decode("utf-8")
    if m == "base32":
        return base64.b32decode(raw.encode("ascii")).decode("utf-8")
    if m == "hex":
        return bytes.fromhex(raw).decode("utf-8")
    if m == "url":
        return urllib.parse.unquote(raw)
    if m == "rot13":
        return codecs.decode(raw, "rot_13")
    raise ValueError(f"Modo desconhecido: {mode}")
