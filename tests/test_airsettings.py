import os

from airsettings import (
    DEFAULT_SETTINGS,
    LANGUAGES,
    download_dir,
    language,
    normalize_app_config,
    notifications_enabled,
    section,
    transfer_sources,
)


def test_defaults_and_normalization():
    cfg = normalize_app_config({})
    assert cfg["language"] == "pt"
    assert cfg["big_picture"]["enabled"] is False
    assert cfg["integrations"]["discord"] is True
    assert cfg["notifications"]["enabled"] is True
    assert cfg["transfer"]["use_games"] is True
    assert set(LANGUAGES) == {"pt", "en", "es", "fr"}


def test_invalid_values_are_coerced():
    cfg = normalize_app_config({
        "language": "xx",
        "big_picture": {"enabled": 1, "fullscreen": 0},
        "notifications": {"enabled": "sim", "login": None},
        "transfer": {"download_dir": "  C:/jogos  "},
        "custom_key": 42,
    })
    assert cfg["language"] == "pt"
    assert cfg["big_picture"]["enabled"] is True
    assert cfg["big_picture"]["fullscreen"] is False
    assert cfg["notifications"]["enabled"] is True
    assert cfg["notifications"]["login"] is False
    assert cfg["transfer"]["download_dir"] == "C:/jogos"
    assert cfg["custom_key"] == 42


def test_sections_sources_and_language():
    cfg = {
        "language": "en",
        "notifications": {"enabled": True, "login": False},
        "transfer": {"use_updates": True, "use_games": False, "use_emulation": True},
    }
    assert language(cfg) == "en"
    assert section(cfg, "big_picture") == DEFAULT_SETTINGS["big_picture"]
    assert transfer_sources(cfg) == ["updates", "emulation"]
    assert notifications_enabled(cfg) is True
    assert notifications_enabled(cfg, "login") is False
    assert notifications_enabled({"notifications": {"enabled": False}}) is False
    assert download_dir({}, "/base") == os.path.join("/base", "downloads")
    assert download_dir({"transfer": {"download_dir": "D:/roms"}}, "/base") == "D:/roms"
