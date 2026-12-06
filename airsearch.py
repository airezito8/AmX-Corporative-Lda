"""airsearch.py — Pesquisa, ranking e atalhos da app AmX.

Mantém a lógica fora do Tk para poder ser testada sem abrir janelas.
A paleta de comandos usa `search_items` para procurar páginas e registos;
os favoritos/recentes são listas de ids persistidas no `ui_config.json`.
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher


def normalize(text: object) -> str:
    """Minúsculas, sem acentos e com pontuação convertida em espaços."""
    raw = unicodedata.normalize("NFKD", str(text or ""))
    raw = "".join(ch for ch in raw if not unicodedata.combining(ch))
    raw = raw.lower()
    raw = re.sub(r"[^a-z0-9]+", " ", raw)
    return re.sub(r"\s+", " ", raw).strip()


def _keyword_text(keywords: object) -> str:
    if isinstance(keywords, str):
        values = [keywords]
    elif isinstance(keywords, (list, tuple, set)):
        values = list(keywords)
    else:
        values = []
    return " ".join(normalize(v) for v in values if v)


def score(query: str, text: str, keywords: object = ()) -> int:
    """Pontuação simples e determinística para ordenar resultados.

    0 significa que não há correspondência. Valores maiores aparecem
    primeiro; não há dependências externas nem fuzzy library.
    """
    q = normalize(query)
    if not q:
        return 0
    haystack = normalize(text)
    combined = (haystack + " " + _keyword_text(keywords)).strip()
    if not combined:
        return 0
    if q == haystack:
        return 1200
    if haystack.startswith(q):
        return 900 + min(len(q), 50)
    if q in haystack:
        return 700
    query_tokens = [t for t in q.split() if t]
    hay_tokens = set(combined.split())
    if query_tokens and all(t in hay_tokens for t in query_tokens):
        return 500
    if all(t in combined for t in query_tokens):
        return 350
    matched = sum(1 for t in query_tokens if any(w.startswith(t) for w in hay_tokens))
    if matched:
        return 200 + matched * 20
    ratio = SequenceMatcher(None, q, haystack).ratio()
    if ratio >= 0.72:
        return int(ratio * 150)
    return 0


def search_items(query: str, items: list[dict], limit: int = 12) -> list[dict]:
    """Devolve os melhores itens para `query`, preservando a ordem se vazia."""
    if limit <= 0:
        return []
    q = normalize(query)
    if not q:
        return list(items)[:limit]
    ranked = []
    for item in items:
        value = score(
            q,
            item.get("title", ""),
            item.get("keywords", ()) or item.get("subtitle", ""),
        )
        if value:
            ranked.append((value, normalize(item.get("title", "")), item))
    ranked.sort(key=lambda row: (-row[0], row[1]))
    return [item for _, _, item in ranked[:limit]]


def merge_recent(current: list[str] | None, item_id: str, limit: int = 6) -> list[str]:
    """Coloca `item_id` à frente, remove duplicados e limita o tamanho."""
    if not item_id:
        return list(current or [])[: max(1, limit)]
    result = [item_id]
    for existing in current or []:
        if existing != item_id and existing not in result:
            result.append(existing)
    return result[: max(1, limit)]


def toggle_favorite(current: list[str] | None, item_id: str) -> list[str]:
    """Adiciona/remove um id da lista de favoritos."""
    result = list(current or [])
    if not item_id:
        return result
    if item_id in result:
        result.remove(item_id)
    else:
        result.insert(0, item_id)
    return result


_MODIFIERS = {
    "ctrl": "Control",
    "control": "Control",
    "shift": "Shift",
    "alt": "Alt",
    "meta": "Meta",
    "win": "Meta",
    "super": "Meta",
}


def shortcut_to_tk(value: str, default: str = "Ctrl+K") -> str:
    """Converte 'Ctrl+K' no sequence Tk '<Control-k>'.

    Devolve "" se o atalho for inválido; o chamador deve usar o default.
    """
    raw = (value or default or "").strip()
    parts = [p.strip() for p in raw.split("+") if p.strip()]
    if not parts:
        return ""
    modifiers: list[str] = []
    key = ""
    for part in parts:
        lowered = part.lower()
        if lowered in _MODIFIERS:
            modifier = _MODIFIERS[lowered]
            if modifier not in modifiers:
                modifiers.append(modifier)
            continue
        if key:
            return ""
        key = part
    if not key:
        return ""
    if not (re.fullmatch(r"[A-Za-z0-9]", key) or re.fullmatch(r"F(?:[1-9]|1[0-2])", key, re.I)):
        return ""
    key = key.lower() if len(key) == 1 else key.upper()
    return "<" + "-".join(modifiers + [key]) + ">"


def shortcut_label(value: str, default: str = "Ctrl+K") -> str:
    """Etiqueta legível para mostrar na UI ('Ctrl+K')."""
    sequence = shortcut_to_tk(value, default)
    if not sequence:
        return ""
    names = {"Control": "Ctrl", "Shift": "Shift", "Alt": "Alt", "Meta": "Win"}
    return "+".join(names.get(part, part.upper()) for part in sequence[1:-1].split("-"))
