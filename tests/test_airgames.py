import hashlib
import json
import os

import pytest

from airgames import (
    GAME_CATEGORIES,
    add_to_library,
    build_search_url,
    download_game,
    load_library,
    load_sources,
    parse_catalog,
    search_all,
    search_source,
)


def test_categories_and_sources(tmp_path):
    assert "PS4" in GAME_CATEGORIES and "PS5" in GAME_CATEGORIES

    path = tmp_path / "games_sources.json"
    path.write_text(json.dumps({"sources": [
        {"name": "API A", "url": "https://a.example/j?q={query}", "category": "PS4"},
        {"name": "API B", "url": "https://b.example/j", "enabled": False},
        {"name": "", "url": "https://sem-nome.example"},
    ]}), encoding="utf-8")

    sources = load_sources(str(path))
    assert len(sources) == 2
    assert sources[0]["enabled"] is True
    assert sources[1]["enabled"] is False
    assert load_sources(str(tmp_path / "nao-existe.json")) == []


def test_build_search_url_and_parse_catalog():
    assert build_search_url({"url": "https://x/j?q={query}"}, "god of war") == \
        "https://x/j?q=god+of+war"
    assert build_search_url({"url": "https://x/j"}, "gta") == "https://x/j?q=gta"
    with pytest.raises(ValueError):
        build_search_url({}, "gta")

    payload = {"results": [
        {"title": "Jogo 1", "download": "https://x/1.pkg", "size": "1024", "platform": "PS4"},
        {"name": "Jogo 2", "url": "https://x/2.pkg"},
        {"title": "Sem URL"},
        "lixo",
    ]}
    games = parse_catalog(payload, source_name="API", category="PS5")
    assert [g["title"] for g in games] == ["Jogo 1", "Jogo 2"]
    assert games[0]["size"] == 1024
    assert games[1]["category"] == "PS5"
    assert games[0]["source"] == "API"
    assert parse_catalog([], "API") == []


def test_search_all_filters_and_dedupes():
    def opener(url, timeout):
        return {"items": [
            {"title": "A", "url": "https://x/a.pkg", "platform": "PS4"},
            {"title": "B", "url": "https://x/b.pkg", "platform": "PS4"},
        ]}

    sources = [
        {"name": "S1", "url": "https://s1?q={query}", "category": "PS4", "enabled": True},
        {"name": "Off", "url": "https://off?q={query}", "category": "PS4", "enabled": False},
    ]
    results = search_all(sources, "teste", category="PS4", opener=opener)
    assert len(results) == 2
    assert search_all(sources, "teste", category="PS5", opener=opener) == []

    errors = []
    def boom(url, timeout):
        raise RuntimeError("offline")
    assert search_all([sources[0]], "x", opener=boom, errors=errors) == []
    assert errors and "offline" in errors[0]

    assert search_source({"name": "S", "url": "https://s?q={query}"}, "x", opener=opener)[0]["title"] == "A"


def test_download_and_library(tmp_path):
    source = tmp_path / "jogo.bin"
    source.write_bytes(b"AmX" * 100)
    expected = hashlib.sha256(source.read_bytes()).hexdigest()

    progress = []
    result = download_game(str(source), str(tmp_path / "dest"), "jogo.bin",
                           expected_sha256=expected, progress=lambda done, total: progress.append(done))
    assert os.path.exists(result["path"])
    assert result["bytes"] == 300
    assert result["sha256"] == expected
    assert progress and progress[-1] == 300

    with pytest.raises(ValueError):
        download_game(str(source), str(tmp_path), "x.bin", expected_sha256="0" * 64)
    with pytest.raises(ValueError):
        download_game("", str(tmp_path))

    library_path = str(tmp_path / "games.json")
    add_to_library(library_path, {"title": "Jogo", "url": "https://x/1.pkg"})
    add_to_library(library_path, {"title": "Jogo novo", "url": "https://x/1.pkg"})
    library = load_library(library_path)
    assert len(library) == 1
    assert library[0]["title"] == "Jogo novo"
