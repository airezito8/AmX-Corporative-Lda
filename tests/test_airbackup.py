"""Testes do airbackup."""
from __future__ import annotations

import os
import time
import zipfile

from airbackup import create_backup, prune_backups


def test_create_backup_includes_json_txt_and_profiles(tmp_path):
    base = tmp_path / "app"
    base.mkdir()
    (base / "dados.json").write_text('{"ok": true}', encoding="utf-8")
    (base / "nota.txt").write_text("nota", encoding="utf-8")
    (base / "ignorar.bin").write_bytes(b"x")
    profiles = base / "profile_photos"
    profiles.mkdir()
    (profiles / "foto.png").write_bytes(b"png")
    destination = tmp_path / "backup.zip"

    result = create_backup(str(base), str(destination), str(profiles))

    assert result == str(destination)
    with zipfile.ZipFile(destination) as archive:
        names = set(archive.namelist())
    assert "dados.json" in names
    assert "nota.txt" in names
    assert "profile_photos/foto.png" in names
    assert "ignorar.bin" not in names


def test_create_backup_creates_parent_directory(tmp_path):
    base = tmp_path / "app"
    base.mkdir()
    (base / "dados.json").write_text("{}", encoding="utf-8")
    destination = tmp_path / "backups" / "manual.zip"
    create_backup(str(base), str(destination))
    assert destination.is_file()


def test_prune_backups_keeps_only_the_newest(tmp_path):
    folder = tmp_path / "backups"
    folder.mkdir()
    for index in range(5):
        path = folder / f"auto_backup_{index}.zip"
        path.write_bytes(b"x")
        os.utime(path, (time.time() - 100 + index, time.time() - 100 + index))
    removed = prune_backups(str(folder), keep=2)
    assert removed == 3
    assert sorted(path.name for path in folder.glob("auto_backup_*.zip")) == [
        "auto_backup_3.zip",
        "auto_backup_4.zip",
    ]
