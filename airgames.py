"""airgames.py — Catálogo de jogos por categoria e downloads via APIs configuráveis.

As fontes ficam em ``games_sources.json``::

    {"sources": [
      {"name": "Minha API", "url": "https://api.exemplo.com/jogos?q={query}",
       "category": "PS4", "enabled": true}
    ]}

``{query}`` é substituído pelo termo pesquisado; sem esse marcador, o termo é
acrescentado como ``q=``. A resposta pode ser uma lista ou um objeto com
``items``, ``results``, ``games`` ou ``data``.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.parse
import urllib.request
from typing import Any, Callable

GAME_CATEGORIES: dict[str, dict[str, str]] = {
    "PS4": {"icon": "🎮", "description": "Jogos PS4 (PKG)"},
    "PS5": {"icon": "🕹️", "description": "Jogos PS5"},
    "PS3": {"icon": "💿", "description": "Jogos PS3 (ISO/PKG)"},
    "Retro": {"icon": "👾", "description": "Consolas clássicas e emuladores"},
    "PC": {"icon": "🖥️", "description": "Jogos para PC"},
}

DEFAULT_CATEGORY = "PS4"
MAX_DOWNLOAD = 40 * 1024 ** 3  # 40 GiB
MAX_RESULTS = 300
_TITLE_KEYS = ("title", "name", "game", "titulo", "nome")
_URL_KEYS = ("url", "download", "download_url", "link", "file", "href")
_CATEGORY_KEYS = ("category", "platform", "plataforma", "console")
_SIZE_KEYS = ("size", "size_bytes", "filesize")


def _as_list(payload: Any) -> list:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("items", "results", "games", "data", "jogos"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
    return []


def _first(item: dict, keys: tuple[str, ...]) -> str:
    for key in keys:
        value = item.get(key)
        if value not in (None, ""):
            return str(value).strip()
    return ""


def load_sources(path: str) -> list[dict[str, Any]]:
    """Lê e valida as fontes/APIs de ``games_sources.json``."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return []

    raw = data.get("sources") if isinstance(data, dict) else data
    if not isinstance(raw, list):
        return []

    sources: list[dict[str, Any]] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip()
        url = str(entry.get("url") or "").strip()
        if not name or not url:
            continue
        sources.append({
            "name": name,
            "url": url,
            "category": str(entry.get("category") or "").strip(),
            "enabled": bool(entry.get("enabled", True)),
        })
    return sources


def build_search_url(source: dict[str, Any], query: str) -> str:
    """Constrói o URL de pesquisa da fonte, escapando o termo."""
    url = str(source.get("url") or "").strip()
    if not url:
        raise ValueError("Fonte sem URL.")
    if "{query}" in url:
        return url.replace("{query}", urllib.parse.quote_plus(query or ""))
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}q={urllib.parse.quote_plus(query or '')}"


def parse_catalog(payload: Any, source_name: str = "", category: str = "") -> list[dict[str, Any]]:
    """Normaliza a resposta de uma API numa lista de jogos."""
    games: list[dict[str, Any]] = []
    for entry in _as_list(payload):
        if not isinstance(entry, dict):
            continue
        title = _first(entry, _TITLE_KEYS)
        url = _first(entry, _URL_KEYS)
        if not title or not url:
            continue
        size_raw = _first(entry, _SIZE_KEYS)
        size = None
        if size_raw:
            try:
                size = int(float(size_raw))
            except ValueError:
                size = None
        games.append({
            "title": title,
            "url": url,
            "size": size,
            "category": _first(entry, _CATEGORY_KEYS) or category or "",
            "source": source_name,
        })
    return games


def _fetch_json(url: str, timeout: float) -> Any:
    request = urllib.request.Request(url, headers={"User-Agent": "AmX-Games/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8", errors="replace"))


def search_source(source: dict[str, Any], query: str, timeout: float = 10.0,
                  opener: Callable[[str, float], Any] | None = None) -> list[dict[str, Any]]:
    """Pesquisa numa fonte e devolve os jogos normalizados."""
    url = build_search_url(source, query)
    payload = (opener or _fetch_json)(url, timeout)
    return parse_catalog(payload, str(source.get("name") or ""), str(source.get("category") or ""))


def search_all(sources: list[dict[str, Any]], query: str, category: str | None = None,
               timeout: float = 10.0, opener: Callable[[str, float], Any] | None = None,
               errors: list[str] | None = None) -> list[dict[str, Any]]:
    """Pesquisa em todas as fontes ativas, opcionalmente filtrando por categoria."""
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for source in sources:
        if not source.get("enabled", True):
            continue
        source_category = str(source.get("category") or "")
        if category and source_category and source_category != category:
            continue
        try:
            found = search_source(source, query, timeout, opener)
        except Exception as exc:
            if errors is not None:
                errors.append(f"{source.get('name')}: {exc}")
            continue
        for game in found:
            if category and game.get("category") and game["category"] != category:
                continue
            key = game.get("url") or game.get("title", "")
            if key in seen:
                continue
            seen.add(key)
            results.append(game)
            if len(results) >= MAX_RESULTS:
                return results
    return results


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._ -]+", "_", name or "").strip().strip(".")
    return cleaned[:150] or "jogo.bin"


def download_game(url: str, dest_dir: str, filename: str | None = None,
                  expected_sha256: str | None = None,
                  progress: Callable[[int, int | None], None] | None = None,
                  timeout: float = 60.0) -> dict[str, Any]:
    """Descarrega um jogo para ``dest_dir`` e devolve caminho, bytes e SHA-256."""
    target = (url or "").strip()
    if not target:
        raise ValueError("URL de download vazia.")
    os.makedirs(dest_dir, exist_ok=True)

    if not filename:
        path = urllib.parse.urlparse(target).path
        filename = os.path.basename(path) or "jogo.bin"
    final = os.path.join(dest_dir, _safe_filename(filename))
    tmp = final + ".part"

    total: int | None = None
    received = 0
    digest = hashlib.sha256()
    try:
        if os.path.exists(target):
            source_cm = open(target, "rb")
            total = os.path.getsize(target)
        else:
            request = urllib.request.Request(target, headers={"User-Agent": "AmX-Games/1.0"})
            source_cm = urllib.request.urlopen(request, timeout=timeout)
            length = source_cm.headers.get("Content-Length") if hasattr(source_cm, "headers") else None
            total = int(length) if length and str(length).isdigit() else None

        with source_cm as source, open(tmp, "wb") as out:
            while True:
                chunk = source.read(1024 * 256)
                if not chunk:
                    break
                received += len(chunk)
                if received > MAX_DOWNLOAD:
                    raise ValueError("ficheiro demasiado grande")
                digest.update(chunk)
                out.write(chunk)
                if progress is not None:
                    progress(received, total)

        actual = digest.hexdigest()
        if expected_sha256:
            if actual.lower() != expected_sha256.strip().lower():
                raise ValueError(f"SHA-256 não confere (recebido {actual})")
        os.replace(tmp, final)
        return {"path": final, "bytes": received, "sha256": actual}
    except Exception:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise


def load_library(path: str) -> list[dict[str, Any]]:
    """Lê a biblioteca de jogos descarregados."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return []
    return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []


def add_to_library(path: str, entry: dict[str, Any]) -> list[dict[str, Any]]:
    """Acrescenta (ou atualiza) um jogo na biblioteca, sem duplicados."""
    library = load_library(path)
    url = str(entry.get("url") or "")
    library = [item for item in library if str(item.get("url") or "") != url]
    library.append(dict(entry))
    library = library[-500:]
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(library, fh, indent=2, ensure_ascii=False)
    except OSError:
        pass
    return library
