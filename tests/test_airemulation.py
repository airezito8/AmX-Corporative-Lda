import os

import pytest

from airemulation import (
    EMULATORS,
    build_command,
    extensions_for,
    find_all_emulators,
    find_bios,
    find_emulator,
    load_config,
    save_config,
    scan_roms,
    system_settings,
)


def test_emulator_catalog_and_extensions():
    assert "PS1" in EMULATORS and "PS2" in EMULATORS
    assert ".cue" in extensions_for("PS1")
    assert ".pkg" in extensions_for("PS4")
    assert extensions_for("desconhecido") == []


def test_find_emulator_uses_path_and_folders(tmp_path):
    fake = tmp_path / "PCSX2"
    fake.mkdir()
    exe = fake / "pcsx2-qt.exe"
    exe.write_bytes(b"MZ")

    found = find_emulator("PS2", search_dirs=[str(tmp_path)], which=lambda name: None)
    assert found == str(exe)

    def which(name):
        return "C:/fake/rpcs3.exe" if name == "rpcs3.exe" else None

    assert find_emulator("PS3", search_dirs=[], which=which) == "C:/fake/rpcs3.exe"
    assert find_emulator("PS3", search_dirs=[], which=lambda name: None) == ""

    all_found = find_all_emulators(search_dirs=[str(tmp_path)], which=lambda name: None)
    assert all_found.get("PS2") == str(exe)


def test_scan_roms_and_bios(tmp_path):
    (tmp_path / "jogo.cue").write_bytes(b"x")
    (tmp_path / "jogo.bin").write_bytes(b"x")
    (tmp_path / "nota.txt").write_text("x")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "outro.chd").write_bytes(b"x")

    roms = scan_roms(str(tmp_path), [".cue", ".chd"])
    assert len(roms) == 2
    assert all(not r.endswith(".bin") for r in roms)
    assert scan_roms(str(tmp_path / "nao-existe")) == []

    (tmp_path / "scph1001.bin").write_bytes(b"bios")
    assert find_bios("PS1", str(tmp_path))
    assert find_bios("PS1", str(tmp_path))[0].endswith("scph1001.bin")
    assert find_bios("PS2", str(tmp_path)) == []


def test_commands_and_config(tmp_path):
    assert build_command("C:/emu/rpcs3.exe", "C:/roms/jogo.iso") == ["C:/emu/rpcs3.exe", "C:/roms/jogo.iso"]
    assert build_command("C:/emu/rpcs3.exe") == ["C:/emu/rpcs3.exe"]
    with pytest.raises(ValueError):
        build_command("")

    path = str(tmp_path / "emulation.json")
    assert load_config(path)["systems"] == {}
    cfg = load_config(path)
    cfg["systems"]["PS1"] = {"emulator": "C:/emu/duckstation.exe", "rom_dir": "C:/roms", "bios_dir": ""}
    assert save_config(path, cfg) is True
    reloaded = load_config(path)
    assert system_settings(reloaded, "PS1")["emulator"].endswith("duckstation.exe")
    assert system_settings(reloaded, "PS5") == {"emulator": "", "rom_dir": "", "bios_dir": ""}
