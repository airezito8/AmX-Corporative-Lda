"""airbackup.py — Backups ZIP e rotação, sem dependências externas."""
from __future__ import annotations

import os
import zipfile
from pathlib import Path


def _backup_paths(base_dir: str, profile_dir: str | None = None) -> list[str]:
    base = os.path.abspath(base_dir)
    files: list[str] = []
    if not os.path.isdir(base):
        return files
    for name in sorted(os.listdir(base)):
        path = os.path.join(base, name)
        if os.path.isfile(path) and name.lower().endswith((".json", ".txt")):
            files.append(path)
    if profile_dir and os.path.isdir(profile_dir):
        for root, _dirs, names in os.walk(profile_dir):
            for name in sorted(names):
                path = os.path.join(root, name)
                if os.path.isfile(path):
                    files.append(path)
    return files


def create_backup(base_dir: str, destination: str, profile_dir: str | None = None) -> str:
    """Cria um ZIP com dados JSON/TXT e fotos de perfil. Devolve o caminho."""
    base = os.path.abspath(base_dir)
    dest = os.path.abspath(destination)
    parent = os.path.dirname(dest)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in _backup_paths(base, profile_dir):
            arcname = os.path.relpath(path, base)
            archive.write(path, arcname)
    return dest


def prune_backups(directory: str, keep: int = 10, prefix: str = "auto_backup_") -> int:
    """Remove backups antigos, mantendo os `keep` mais recentes."""
    folder = Path(directory)
    if not folder.is_dir():
        return 0
    keep = max(1, int(keep))
    files = sorted(
        folder.glob(prefix + "*.zip"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    removed = 0
    for old in files[keep:]:
        try:
            old.unlink()
            removed += 1
        except OSError:
            pass
    return removed
