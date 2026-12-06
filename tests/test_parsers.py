"""Testes para os parsers internos: safe_numero e normalize_iptv_entry."""

from __future__ import annotations

import pytest

from _helpers import safe_numero, normalize_iptv_entry


# ── safe_numero ────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "valor,esperado",
    [
        (0, 0.0),
        (1, 1.0),
        (-3.14, -3.14),
        ("42", 42.0),
        ("3.14", 3.14),
        ("  17  ", 17.0),
        ("1 000,5", 1000.5),
        ("abc", 0.0),
        ("", 0.0),
        (None, 0.0),
        (True, 1.0),
        (False, 0.0),
    ],
)
def test_safe_numero(valor, esperado):
    assert safe_numero(valor) == pytest.approx(esperado)


# ── normalize_iptv_entry ───────────────────────────────────────────────


def test_normalize_with_canonical_keys():
    entry = {"name": "SIC", "url": "http://example.com/sic", "group": "PT"}
    out = normalize_iptv_entry(entry)
    assert out == {
        "name": "SIC",
        "url": "http://example.com/sic",
        "group": "PT",
        "logo": "",
    }


def test_normalize_with_tvg_aliases():
    entry = {
        "tvg-name": "RTP",
        "tvg-logo": "http://logo/rtp.png",
        "group-title": "Portugal",
        "display-name": "RTP 1",
    }
    out = normalize_iptv_entry(entry)
    # Ordem de prioridade: name > title > tvg-name > display-name
    # Como 'name' e 'title' estão ausentes, tvg-name ("RTP") ganha
    assert out["name"] == "RTP"
    assert out["logo"] == "http://logo/rtp.png"
    assert out["group"] == "Portugal"
    assert out["url"] == ""


def test_normalize_name_overrides_aliases():
    """Se 'name' estiver presente, ganha sobre todos os aliases."""
    entry = {
        "name": "RTP Principal",
        "tvg-name": "RTP",
        "display-name": "RTP 1",
    }
    out = normalize_iptv_entry(entry)
    assert out["name"] == "RTP Principal"


def test_normalize_missing_url_yields_empty():
    out = normalize_iptv_entry({"name": "Sem Link"})
    assert out["url"] == ""
    assert out["name"] == "Sem Link"


def test_normalize_missing_group_defaults_to_geral():
    out = normalize_iptv_entry({"name": "x", "url": "http://x"})
    assert out["group"] == "Geral"


def test_normalize_strips_whitespace():
    out = normalize_iptv_entry({"name": "  SIC  ", "url": "  http://x  ", "group": "  "})
    assert out["name"] == "SIC"
    assert out["url"] == "http://x"
    assert out["group"] == "Geral"  # grupo vazio cai para "Geral"


def test_normalize_empty_entry():
    out = normalize_iptv_entry({})
    assert out == {"name": "", "url": "", "group": "Geral", "logo": ""}
