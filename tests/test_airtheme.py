"""Testes para airtheme.py (sem abrir janelas Tk)."""

from __future__ import annotations

import airtheme


def test_all_palettes_have_every_key():
    for name, palette in airtheme.PALETTES.items():
        assert set(palette) == set(airtheme.KEYS), name
        for value in palette.values():
            assert airtheme._valid_hex(value), (name, value)


def test_light_maps_dark_background_to_light():
    palette = airtheme.resolve("light")
    mapping = airtheme.build_mapping(palette)
    assert mapping[airtheme.DARK["BG"]] == palette["BG"]
    # Branco é uma cor de fundo legítima no tema claro; não deve virar texto.
    assert mapping.get("#ffffff") == palette["PANEL_BG"]
    assert palette["BG"].lower() != airtheme.DARK["BG"]


def test_custom_accent_is_used():
    palette = airtheme.resolve("dark", "#ff6b35")
    assert palette["ACCENT"] == "#ff6b35"
    assert palette["ACCENT_DIM"] != airtheme.DARK["ACCENT_DIM"]


def test_cyan_accent_is_adapted_for_light_theme():
    palette = airtheme.resolve("light", "#00e5ff")
    assert palette["ACCENT"].lower() != "#00e5ff"


def test_invalid_accent_falls_back():
    palette = airtheme.resolve("dark", "not-a-color")
    assert palette["ACCENT"] == airtheme.DARK["ACCENT"]


def test_set_current_exposes_mapping():
    palette = airtheme.resolve("glass")
    airtheme.set_current(palette)
    assert airtheme.get_mapping()[airtheme.DARK["PANEL_BG"]] == palette["PANEL_BG"]


def test_custom_accent_dim_is_remapped_on_theme_change():
    light = airtheme.resolve("light", "#0077b6")
    airtheme.set_current(light)
    old_dim = light["ACCENT_DIM"]
    glass = airtheme.resolve("glass")
    airtheme.set_current(glass)
    assert airtheme.get_mapping()[old_dim.lower()] == glass["ACCENT_DIM"]
