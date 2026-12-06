"""airguard.py — Proteção de integridade de build, anti-tamper e deteção básica de análise."""
from __future__ import annotations

import hashlib
import os
import sys
from typing import Any

BUILD_WATERMARK = "AMX-CORP-2.4-PROTECTED"


def file_sha256(path: str) -> str:
    """Calcula o SHA-256 de um ficheiro em blocos."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_build_integrity(expected_sha256: str | None = None) -> dict[str, Any]:
    """Verifica a integridade do executável/script atual e deteta debugger Python ativo."""
    target = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
    actual = file_sha256(target) if os.path.exists(target) else ""
    debugger_active = sys.gettrace() is not None
    integrity_ok = True if not expected_sha256 else (actual.lower() == expected_sha256.strip().lower())
    return {
        "frozen": bool(getattr(sys, "frozen", False)),
        "target": target,
        "sha256": actual,
        "debugger_active": debugger_active,
        "integrity_ok": integrity_ok,
        "watermark": BUILD_WATERMARK,
    }
