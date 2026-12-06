"""tools_email_osint.py — OSINT de Email estilo Holehe (100% stdlib, sem dependências)."""
from __future__ import annotations

import hashlib
import json
import re
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_DISPOSABLE_DOMAINS = {
    "mailinator.com", "guerrillamail.com", "tempmail.com", "10minutemail.com",
    "yopmail.com", "trashmail.com", "throwawaymail.com", "getnada.com",
}


def _http_status(url: str, timeout: float = 5.0) -> int | None:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AmX-OSINT/2.4"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status)
    except urllib.error.HTTPError as exc:
        return int(exc.code)
    except Exception:
        return None


def check_gravatar(email: str, timeout: float = 5.0) -> dict[str, Any]:
    digest = hashlib.md5(email.strip().lower().encode("utf-8")).hexdigest()
    url = f"https://www.gravatar.com/avatar/{digest}?d=404"
    status = _http_status(url, timeout=timeout)
    return {
        "service": "Gravatar",
        "exists": status == 200,
        "status": status,
        "url": f"https://www.gravatar.com/{digest}" if status == 200 else None,
    }


def check_github_email(email: str, timeout: float = 5.0) -> dict[str, Any]:
    url = f"https://api.github.com/search/users?q={urllib.request.quote(email)}+in:email"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "AmX-OSINT/2.4", "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            total = int(data.get("total_count", 0))
            items = data.get("items") or []
            return {
                "service": "GitHub",
                "exists": total > 0,
                "status": int(resp.status),
                "url": items[0].get("html_url") if items else None,
            }
    except urllib.error.HTTPError as exc:
        return {"service": "GitHub", "exists": False, "status": int(exc.code), "url": None}
    except Exception:
        return {"service": "GitHub", "exists": False, "status": None, "url": None}


def check_keybase(email: str, timeout: float = 5.0) -> dict[str, Any]:
    url = f"https://keybase.io/_/api/1.0/user/lookup.json?email={urllib.request.quote(email)}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "AmX-OSINT/2.4"}), timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            them = data.get("them")
            exists = bool(them)
            return {"service": "Keybase", "exists": exists, "status": int(resp.status), "url": None}
    except Exception:
        return {"service": "Keybase", "exists": False, "status": None, "url": None}


def check_email_osint(email: str, timeout: float = 5.0, offline: bool = False) -> dict[str, Any]:
    """Executa verificação OSINT multi-serviço para um endereço de email."""
    raw = (email or "").strip().lower()
    if not _EMAIL_RE.match(raw):
        raise ValueError(f"Email inválido: '{email}'")

    local, domain = raw.split("@", 1)
    is_disposable = domain in _DISPOSABLE_DOMAINS
    gravatar_hash = hashlib.md5(raw.encode("utf-8")).hexdigest()

    results: list[dict[str, Any]] = []
    if not offline:
        checks = [check_gravatar, check_github_email, check_keybase]
        with ThreadPoolExecutor(max_workers=3) as pool:
            futs = [pool.submit(fn, raw, timeout) for fn in checks]
            for fut in as_completed(futs):
                results.append(fut.result())
        results.sort(key=lambda r: r["service"])

    return {
        "email": raw,
        "local": local,
        "domain": domain,
        "is_disposable": is_disposable,
        "gravatar_md5": gravatar_hash,
        "services": results,
        "found_count": sum(1 for r in results if r.get("exists")),
    }
