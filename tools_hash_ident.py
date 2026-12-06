"""tools_hash_ident.py — Identificador e gerador de hashes usando apenas stdlib."""
from __future__ import annotations

import hashlib
import re
from typing import Any

_HEX_RE = re.compile(r"^[0-9a-fA-F]+$")


def identify_hash(digest: str) -> list[str]:
    """Identifica possíveis algoritmos de hash com base no formato e comprimento."""
    raw = (digest or "").strip()
    if not raw:
        return []

    candidates: list[str] = []
    if raw.startswith(("$2a$", "$2b$", "$2y$")) and len(raw) == 60:
        return ["bcrypt"]
    if raw.startswith("$argon2"):
        return ["Argon2"]
    if raw.startswith("$6$"):
        return ["SHA-512 (crypt)"]
    if raw.startswith("$5$"):
        return ["SHA-256 (crypt)"]

    if _HEX_RE.match(raw):
        length = len(raw)
        by_len = {
            32: ["MD5", "NTLM", "MD4"],
            40: ["SHA-1", "RIPEMD-160"],
            56: ["SHA-224", "SHA3-224"],
            64: ["SHA-256", "SHA3-256", "BLAKE2s"],
            96: ["SHA-384", "SHA3-384"],
            128: ["SHA-512", "SHA3-512", "BLAKE2b"],
        }
        candidates.extend(by_len.get(length, []))
    return candidates


def compute_hashes(text: str) -> dict[str, str]:
    """Calcula múltiplos digests (MD5, SHA-1, SHA-256, SHA-512, BLAKE2b) para um texto."""
    data = (text or "").encode("utf-8")
    return {
        "md5": hashlib.md5(data).hexdigest(),
        "sha1": hashlib.sha1(data).hexdigest(),
        "sha256": hashlib.sha256(data).hexdigest(),
        "sha512": hashlib.sha512(data).hexdigest(),
        "blake2b": hashlib.blake2b(data).hexdigest(),
    }
