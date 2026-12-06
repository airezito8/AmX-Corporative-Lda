"""tools_jwt_inspector.py — Inspeciona, descodifica e valida tokens JWT sem dependências."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from datetime import datetime, timezone
from typing import Any


def _b64url_decode(segment: str) -> bytes:
    padded = segment + "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii"))


def _format_ts(ts: Any) -> str | None:
    if not isinstance(ts, (int, float)):
        return None
    try:
        return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    except (OverflowError, OSError, ValueError):
        return None


def inspect_jwt(token: str, secret: str | None = None, now: float | None = None) -> dict[str, Any]:
    """Descodifica um JWT e devolve header, payload, avisos de segurança e estado de expiração."""
    raw = (token or "").strip()
    if not raw:
        raise ValueError("Token JWT vazio.")
    parts = raw.split(".")
    if len(parts) != 3:
        raise ValueError(f"Formato JWT inválido: esperados 3 segmentos, encontrados {len(parts)}.")

    header_b64, payload_b64, sig_b64 = parts
    try:
        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"Falha ao descodificar header/payload JSON: {exc}") from exc

    if not isinstance(header, dict) or not isinstance(payload, dict):
        raise ValueError("Header e payload do JWT têm de ser objetos JSON.")

    warnings: list[str] = []
    alg = str(header.get("alg", "")).strip()
    if not alg or alg.lower() == "none":
        warnings.append("Algoritmo 'none' ou ausente — token não assinado!")

    current_ts = time.time() if now is None else float(now)
    expired = False
    not_yet_valid = False

    exp = payload.get("exp")
    if isinstance(exp, (int, float)) and current_ts >= exp:
        expired = True
        warnings.append("Token expirado (exp).")

    nbf = payload.get("nbf")
    if isinstance(nbf, (int, float)) and current_ts < nbf:
        not_yet_valid = True
        warnings.append("Token ainda não é válido (nbf).")

    signature_valid: bool | None = None
    if secret is not None and secret != "":
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        alg_map = {
            "HS256": hashlib.sha256,
            "HS384": hashlib.sha384,
            "HS512": hashlib.sha512,
        }
        hash_fn = alg_map.get(alg.upper())
        if hash_fn is None:
            warnings.append(f"Verificação HMAC não suportada para algoritmo '{alg}'.")
        else:
            expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hash_fn).digest()
            expected_b64 = base64.urlsafe_b64encode(expected_sig).rstrip(b"=").decode("ascii")
            signature_valid = hmac.compare_digest(expected_b64, sig_b64)

    return {
        "header": header,
        "payload": payload,
        "alg": alg,
        "expired": expired,
        "not_yet_valid": not_yet_valid,
        "signature_valid": signature_valid,
        "timestamps": {
            "iat": _format_ts(payload.get("iat")),
            "nbf": _format_ts(nbf),
            "exp": _format_ts(exp),
        },
        "warnings": warnings,
    }
