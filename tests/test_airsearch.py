"""Testes do módulo airsearch (sem Tk)."""
from __future__ import annotations

from airsearch import (
    merge_recent,
    normalize,
    score,
    search_items,
    shortcut_label,
    shortcut_to_tk,
    toggle_favorite,
)


def test_normalize_removes_accents_and_punctuation():
    assert normalize("Investigação — OSINT!") == "investigacao osint"
    assert normalize("  João   Silva  ") == "joao silva"


def test_score_prefers_exact_and_prefix():
    assert score("casos", "Casos") > score("casos", "Casos arquivados")
    assert score("casos", "Casos arquivados") > 0


def test_score_matches_keywords_without_accents():
    assert score("investigacao", "Página", ["Investigação", "OSINT"]) > 0
    assert score("zzzz", "Casos") == 0


def test_search_items_ranks_and_limits():
    items = [
        {"title": "Casos", "subtitle": "Investigação"},
        {"title": "Clientes", "subtitle": "Investigação"},
        {"title": "Ferramentas", "subtitle": "Utilitários"},
    ]
    found = search_items("cliente", items, limit=2)
    assert [item["title"] for item in found] == ["Clientes"]


def test_search_items_empty_returns_original_order():
    items = [{"title": "A"}, {"title": "B"}, {"title": "C"}]
    assert search_items("", items, limit=2) == items[:2]


def test_merge_recent_moves_to_front_and_deduplicates():
    assert merge_recent(["a", "b", "c"], "b", limit=3) == ["b", "a", "c"]
    assert merge_recent(["a", "b"], "d", limit=2) == ["d", "a"]


def test_toggle_favorite_adds_and_removes():
    assert toggle_favorite([], "page:a") == ["page:a"]
    assert toggle_favorite(["page:a"], "page:a") == []
    assert toggle_favorite(["page:a"], "page:b") == ["page:b", "page:a"]


def test_shortcut_conversion_and_validation():
    assert shortcut_to_tk("Ctrl+K") == "<Control-k>"
    assert shortcut_to_tk("Ctrl+Shift+P") == "<Control-Shift-p>"
    assert shortcut_to_tk("F5") == "<F5>"
    assert shortcut_to_tk("tecla-invalida") == ""
    assert shortcut_label("Ctrl+Shift+P") == "Ctrl+Shift+P"
