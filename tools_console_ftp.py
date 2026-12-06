"""tools_console_ftp.py — Ligação FTP e transferência de ficheiros para PS4 / PS5 (stdlib)."""
from __future__ import annotations

import ftplib
import os
import posixpath
import socket
from typing import Any

DEFAULT_PORT = 2121

CONSOLE_PRESETS: dict[str, dict[str, Any]] = {
    "PS4 (GoldHEN FTP)": {"port": 2121, "user": "anonymous", "root": "/data"},
    "PS5 (FTP Payload)": {"port": 2121, "user": "anonymous", "root": "/data"},
}


def _validate_port(port) -> int:
    """Valida a porta FTP e devolve-a como inteiro."""
    try:
        port_num = int(port)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Porta FTP inválida: {port}") from exc
    if not (1 <= port_num <= 65535):
        raise ValueError(f"Porta FTP fora do intervalo 1-65535: {port_num}")
    return port_num


def _connect(host: str, port: int = DEFAULT_PORT, user: str = "anonymous",
             password: str = "", timeout: float = 8.0) -> ftplib.FTP:
    """Abre uma sessão FTP passiva para a consola, com validação do endereço."""
    ip = (host or "").strip()
    if not ip:
        raise ValueError("Endereço IP da consola vazio.")
    port_num = _validate_port(port)

    ftp = ftplib.FTP()
    ftp.encoding = "utf-8"
    ftp.connect(ip, port_num, timeout=timeout)
    ftp.login(user or "anonymous", password or "")
    ftp.set_pasv(True)
    return ftp


def _close(ftp: ftplib.FTP) -> None:
    try:
        ftp.close()
    except Exception:
        pass


def check_console_connection(host: str, port: int = DEFAULT_PORT,
                             timeout: float = 3.0) -> dict[str, Any]:
    """Testa a ligação TCP e recolhe o banner FTP da consola (PS4/PS5)."""
    ip = (host or "").strip()
    if not ip:
        raise ValueError("Endereço IP da consola vazio.")
    port_num = _validate_port(port)
    try:
        with socket.create_connection((ip, port_num), timeout=timeout):
            pass
    except OSError as exc:
        return {"host": ip, "port": port_num, "reachable": False, "error": str(exc)}

    banner = ""
    try:
        ftp = ftplib.FTP()
        ftp.encoding = "utf-8"
        ftp.connect(ip, port_num, timeout=timeout)
        banner = (ftp.getwelcome() or "").strip()
        _close(ftp)
    except Exception:
        banner = ""
    return {"host": ip, "port": port_num, "reachable": True, "banner": banner}


def list_console_dir(host: str, port: int = DEFAULT_PORT, user: str = "anonymous",
                     password: str = "", path: str = "/",
                     timeout: float = 8.0) -> list[str]:
    """Lista ficheiros e pastas na consola via FTP."""
    ftp = _connect(host, port, user, password, timeout)
    try:
        if path:
            ftp.cwd(path)
        return ftp.nlst()
    finally:
        _close(ftp)


def list_console_dir_detailed(host: str, port: int = DEFAULT_PORT, user: str = "anonymous",
                              password: str = "", path: str = "/",
                              timeout: float = 8.0) -> list[dict[str, Any]]:
    """Lista a pasta com tipo, tamanho e data (MLSD), com recurso a NLST."""
    ftp = _connect(host, port, user, password, timeout)
    try:
        if path:
            ftp.cwd(path)
        entries: list[dict[str, Any]] = []
        try:
            for name, facts in ftp.mlsd():
                if name in (".", ".."):
                    continue
                entries.append({
                    "name": name,
                    "type": facts.get("type", "file"),
                    "size": int(facts.get("size") or 0),
                    "modified": facts.get("modify", ""),
                })
        except (ftplib.error_perm, ftplib.error_temp, AttributeError):
            entries = [{"name": n, "type": "unknown", "size": 0, "modified": ""}
                       for n in ftp.nlst() if n not in (".", "..")]
        entries.sort(key=lambda item: (item["type"] != "dir", item["name"].lower()))
        return entries
    finally:
        _close(ftp)


def upload_to_console(host: str, port: int = DEFAULT_PORT, user: str = "anonymous",
                      password: str = "", local_path: str = "", remote_path: str = "",
                      timeout: float = 20.0) -> dict[str, Any]:
    """Envia um ficheiro local para a consola via FTP."""
    local = (local_path or "").strip()
    if not local or not os.path.isfile(local):
        raise ValueError(f"Ficheiro local não encontrado: {local_path or '(vazio)'}")
    remote = (remote_path or "").strip() or f"/{os.path.basename(local)}"
    size = os.path.getsize(local)

    ftp = _connect(host, port, user, password, timeout)
    try:
        remote_dir = posixpath.dirname(remote)
        if remote_dir and remote_dir != "/":
            try:
                ftp.cwd(remote_dir)
            except (ftplib.error_perm, ftplib.error_temp):
                pass
        with open(local, "rb") as fh:
            ftp.storbinary(f"STOR {posixpath.basename(remote)}", fh)
    finally:
        _close(ftp)
    return {"local_path": local, "remote_path": remote, "bytes": size}


def download_from_console(host: str, port: int = DEFAULT_PORT, user: str = "anonymous",
                          password: str = "", remote_path: str = "", local_path: str = "",
                          timeout: float = 20.0) -> dict[str, Any]:
    """Descarrega um ficheiro da consola para o disco local via FTP."""
    remote = (remote_path or "").strip()
    if not remote:
        raise ValueError("Caminho remoto vazio.")
    local = (local_path or "").strip() or f"./{posixpath.basename(remote)}"
    parent = os.path.dirname(local)
    if parent:
        os.makedirs(parent, exist_ok=True)

    received = 0
    ftp = _connect(host, port, user, password, timeout)
    try:
        with open(local, "wb") as fh:
            def _write(chunk: bytes) -> None:
                nonlocal received
                received += len(chunk)
                fh.write(chunk)

            ftp.retrbinary(f"RETR {remote}", _write)
    finally:
        _close(ftp)
    return {"remote_path": remote, "local_path": local, "bytes": received}
