"""airemulation.py — Emuladores PlayStation, pastas de ROMs e BIOS (stdlib).

Não inclui BIOS nem ROMs: apenas deteta emuladores instalados, organiza as
pastas do utilizador e lança o emulador escolhido.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import Any

EMULATORS: dict[str, dict[str, Any]] = {
    "PS1": {
        "name": "DuckStation / ePSXe",
        "executables": ["duckstation-qt-x64-ReleaseLTCG.exe", "duckstation-qt-x64-Release.exe",
                        "duckstation.exe", "ePSXe.exe"],
        "dirs": ["DuckStation", "duckstation", "ePSXe"],
        "extensions": [".bin", ".cue", ".chd", ".iso", ".pbp", ".img", ".ecm"],
    },
    "PS2": {
        "name": "PCSX2",
        "executables": ["pcsx2-qt.exe", "pcsx2.exe"],
        "dirs": ["PCSX2", "pcsx2"],
        "extensions": [".iso", ".chd", ".bin", ".gz", ".cso"],
    },
    "PSP": {
        "name": "PPSSPP",
        "executables": ["PPSSPPWindows64.exe", "PPSSPPWindows.exe", "PPSSPP.exe"],
        "dirs": ["PPSSPP", "ppsspp"],
        "extensions": [".iso", ".cso", ".chd", ".pbp"],
    },
    "PS3": {
        "name": "RPCS3",
        "executables": ["rpcs3.exe"],
        "dirs": ["RPCS3", "rpcs3"],
        "extensions": [".iso", ".pkg", ".bin", ".elf"],
    },
    "PS4": {
        "name": "shadPS4",
        "executables": ["shadPS4.exe", "shadps4.exe"],
        "dirs": ["shadPS4", "shadps4"],
        "extensions": [".pkg", ".elf"],
    },
}

BIOS_FILES: dict[str, list[str]] = {
    "PS1": ["scph1001.bin", "scph5501.bin", "scph7001.bin", "scph7502.bin"],
    "PS2": ["scph10000.bin", "scph39001.bin", "bios.bin"],
    "PSP": [],
    "PS3": [],
    "PS4": [],
}

_CONFIG_VERSION = 1


def extensions_for(system: str) -> list[str]:
    """Extensões de ROM aceites pelo sistema indicado."""
    return list(EMULATORS.get(system, {}).get("extensions", []))


def _search_roots(search_dirs: list[str] | None = None) -> list[str]:
    if search_dirs is not None:
        return [d for d in search_dirs if d]
    candidates = [
        os.environ.get("ProgramFiles"),
        os.environ.get("ProgramFiles(x86)"),
        os.environ.get("LOCALAPPDATA"),
        os.environ.get("USERPROFILE"),
        os.path.expanduser("~"),
        os.path.expanduser("~/Desktop"),
    ]
    return [d for d in candidates if d and os.path.isdir(d)]


def find_emulator(system: str, search_dirs: list[str] | None = None,
                  which=None) -> str:
    """Procura o executável de um emulador no PATH e em pastas habituais."""
    config = EMULATORS.get(system)
    if not config:
        return ""
    resolver = which or shutil.which
    for exe in config["executables"]:
        found = resolver(exe)
        if found:
            return str(found)

    for root in _search_roots(search_dirs):
        for folder in config["dirs"]:
            for exe in config["executables"]:
                path = os.path.join(root, folder, exe)
                if os.path.isfile(path):
                    return path
    return ""


def find_all_emulators(search_dirs: list[str] | None = None, which=None) -> dict[str, str]:
    """Deteta um emulador por sistema; devolve apenas os encontrados."""
    found: dict[str, str] = {}
    for system in EMULATORS:
        path = find_emulator(system, search_dirs, which)
        if path:
            found[system] = path
    return found


def scan_roms(folder: str, extensions: list[str] | None = None, limit: int = 500) -> list[str]:
    """Lista ficheiros de ROM compatíveis numa pasta (recursivo)."""
    if not folder or not os.path.isdir(folder):
        return []
    if extensions is None:
        extensions = sorted({ext for cfg in EMULATORS.values() for ext in cfg["extensions"]})
    wanted = tuple(ext.lower() for ext in extensions)
    if not wanted:
        return []
    found: list[str] = []
    for root, _dirs, files in os.walk(folder):
        for name in files:
            if name.lower().endswith(wanted):
                found.append(os.path.join(root, name))
                if len(found) >= limit:
                    return sorted(found)
    return sorted(found)


def find_bios(system: str, folder: str) -> list[str]:
    """Devolve ficheiros de BIOS conhecidos presentes na pasta."""
    if not folder or not os.path.isdir(folder):
        return []
    wanted = {name.lower() for name in BIOS_FILES.get(system, [])}
    matches: list[str] = []
    for root, _dirs, files in os.walk(folder):
        for name in files:
            if name.lower() in wanted:
                matches.append(os.path.join(root, name))
    return sorted(matches)


def build_command(emulator: str, rom: str | None = None) -> list[str]:
    """Constrói a linha de comando do emulador, com ROM opcional."""
    exe = (emulator or "").strip()
    if not exe:
        raise ValueError("Caminho do emulador vazio.")
    command = [exe]
    if rom:
        command.append(rom)
    return command


def launch(emulator: str, rom: str | None = None) -> list[str]:
    """Lança o emulador (com a ROM, se indicada) sem bloquear a app."""
    command = build_command(emulator, rom)
    subprocess.Popen(command, cwd=os.path.dirname(command[0]) or None)
    return command


def load_config(path: str) -> dict[str, Any]:
    """Lê a configuração de emulação; devolve estrutura vazia se não existir."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {"version": _CONFIG_VERSION, "systems": {}}
    if not isinstance(data, dict):
        return {"version": _CONFIG_VERSION, "systems": {}}
    systems = data.get("systems")
    data["systems"] = systems if isinstance(systems, dict) else {}
    return data


def save_config(path: str, config: dict[str, Any]) -> bool:
    """Guarda a configuração de emulação (silencioso em erros de disco)."""
    payload = dict(config or {})
    payload.setdefault("version", _CONFIG_VERSION)
    if not isinstance(payload.get("systems"), dict):
        payload["systems"] = {}
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
        return True
    except OSError:
        return False


def system_settings(config: dict[str, Any], system: str) -> dict[str, str]:
    """Devolve as definições guardadas de um sistema."""
    systems = (config or {}).get("systems") or {}
    entry = systems.get(system) if isinstance(systems, dict) else None
    if not isinstance(entry, dict):
        return {"emulator": "", "rom_dir": "", "bios_dir": ""}
    return {
        "emulator": str(entry.get("emulator") or ""),
        "rom_dir": str(entry.get("rom_dir") or ""),
        "bios_dir": str(entry.get("bios_dir") or ""),
    }
