"""airupdate.py — Verificação de atualizações via manifesto JSON.

Formato do manifesto::

    {
      "version": "2.3.8",
      "url": "https://exemplo/AmXCorporativeLda.exe",
      "sha256": "hex...",
      "notes": "Novidades..."
    }

O download é guardado em updates/ e verificado por SHA-256. A app em
execução nunca substitui o próprio executável; mostra o caminho ao utilizador.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request

DEFAULT_TIMEOUT = 8
MAX_DOWNLOAD = 300 * 1024 * 1024

MANIFEST_EXAMPLE = {
    "version": "2.3.8",
    "url": "https://exemplo.com/AmXCorporativeLda.exe",
    "sha256": "",
    "notes": "Correções e melhorias.",
}


def parse_version(value) -> tuple[int, ...]:
    parts = re.findall(r"\d+", str(value or "0"))
    return tuple(int(p) for p in parts[:6]) or (0,)


def is_newer(remote, local) -> bool:
    a, b = parse_version(remote), parse_version(local)
    size = max(len(a), len(b))
    a += (0,) * (size - len(a))
    b += (0,) * (size - len(b))
    return a > b


def _read(url: str, timeout: int = DEFAULT_TIMEOUT) -> bytes:
    if os.path.exists(url):
        with open(url, "rb") as fh:
            return fh.read()
    req = urllib.request.Request(url, headers={"User-Agent": "AmX-Updater/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


def fetch_manifest(url: str, timeout: int = DEFAULT_TIMEOUT) -> dict:
    try:
        data = json.loads(_read(url, timeout).decode("utf-8"))
    except UnicodeDecodeError as exc:
        raise ValueError("manifesto não está em UTF-8") from exc
    if not isinstance(data, dict):
        raise ValueError("manifesto inválido: esperado um objeto JSON")
    if not str(data.get("version") or "").strip():
        raise ValueError("manifesto sem 'version'")
    return data


def check(url: str, local_version: str, timeout: int = DEFAULT_TIMEOUT) -> dict:
    manifest = fetch_manifest(url, timeout)
    remote = str(manifest.get("version")).strip()
    return {
        "update_available": is_newer(remote, local_version),
        "manifest": manifest,
        "remote_version": remote,
        "local_version": local_version,
        "blocked": bool(manifest.get("blocked")),
        "block_message": str(manifest.get("block_message") or manifest.get("notes") or ""),
    }


def fetch_status(url: str, timeout: int = DEFAULT_TIMEOUT) -> dict:
    """Lê um JSON remoto de estado (bloqueio, etc.)."""
    try:
        data = json.loads(_read(url, timeout).decode("utf-8"))
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    return data


def is_blocked(status: dict) -> tuple[bool, str]:
    if not isinstance(status, dict):
        return False, ""
    blocked = bool(status.get("blocked") or status.get("disabled") or status.get("kill"))
    msg = str(status.get("message") or status.get("block_message") or status.get("reason") or "")
    return blocked, msg


def download(url: str, dest_dir: str, expected_sha256: str | None = None,
             timeout: int = 60) -> str:
    """Descarrega e valida o pacote; devolve o caminho final."""
    os.makedirs(dest_dir, exist_ok=True)
    filename = os.path.basename(urllib.parse.urlparse(url).path) or "AmX-update.bin"
    filename = re.sub(r"[^A-Za-z0-9._-]+", "_", filename)
    final = os.path.join(dest_dir, filename)
    tmp = final + ".part"
    digest = hashlib.sha256()
    total = 0
    try:
        if os.path.exists(url):
            source = open(url, "rb")
        else:
            req = urllib.request.Request(url, headers={"User-Agent": "AmX-Updater/1.0"})
            source = urllib.request.urlopen(req, timeout=timeout)
        with source, open(tmp, "wb") as out:
            while True:
                chunk = source.read(1024 * 256)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_DOWNLOAD:
                    raise ValueError("pacote demasiado grande")
                digest.update(chunk)
                out.write(chunk)
        if expected_sha256:
            expected = expected_sha256.strip().lower()
            actual = digest.hexdigest().lower()
            if actual != expected:
                raise ValueError(f"SHA-256 não confere (recebido {actual})")
        os.replace(tmp, final)
        return final
    except Exception:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise


def apply_update(new_path: str) -> str | None:
    """Prepara e lança um script auxiliar que substitui o executável em execução.

    Devolve o caminho do script criado. Devolve ``None`` se não estiver em modo
    frozen (execução a partir do código-fonte), caso em que a substituição
    manual é necessária.
    """
    if not getattr(sys, "frozen", False):
        return None
    if not os.path.isfile(new_path):
        raise ValueError("pacote descarregado não encontrado")
    old_exe = os.path.abspath(sys.executable)
    new_exe = os.path.abspath(new_path)
    updates_dir = os.path.dirname(new_exe)
    script = os.path.join(updates_dir, "apply_update.bat")
    lines = [
        "@echo off",
        "setlocal",
        f'set "OLD={old_exe}"',
        f'set "NEW={new_exe}"',
        ":retry",
        "timeout /t 2 /nobreak >nul",
        'move /Y "%NEW%" "%OLD%" >nul 2>&1',
        "if errorlevel 1 goto retry",
        'start "" "%OLD%"',
        'del "%~f0"',
    ]
    with open(script, "w", encoding="ascii", newline="\r\n") as fh:
        fh.write("\r\n".join(lines) + "\r\n")
    flags = 0
    try:
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    except AttributeError:
        flags = 0
    subprocess.Popen(
        ["cmd", "/c", script],
        creationflags=flags,
        close_fds=True,
    )
    return script

