"""Testes para aircache.py."""

from __future__ import annotations

import os
import time

import pytest

from aircache import CacheEntry, DiskCache, _make_key


@pytest.fixture
def cache(tmp_dir, monkeypatch):
    monkeypatch.setenv("AIRCACHE_DIR", os.path.join(tmp_dir, "cache"))
    return DiskCache()


# ── CacheEntry ─────────────────────────────────────────────────────────


def test_cache_entry_not_expired_without_ttl():
    e = CacheEntry(value=1, ttl_seconds=None, stored_at=time.time())
    assert e.is_expired() is False


def test_cache_entry_expired_with_short_ttl():
    e = CacheEntry(value=1, ttl_seconds=0.001, stored_at=time.time() - 1)
    assert e.is_expired() is True


def test_cache_entry_roundtrip():
    e = CacheEntry(value={"x": 1}, ttl_seconds=60, stored_at=1000.0)
    d = e.to_dict()
    assert d["v"] == 1
    assert d["value"] == {"x": 1}
    e2 = CacheEntry.from_dict(d)
    assert e2.value == {"x": 1}


# ── _make_key ──────────────────────────────────────────────────────────


def test_make_key_is_deterministic():
    k1 = _make_key("whois", {"domain": "example.com"})
    k2 = _make_key("whois", {"domain": "example.com"})
    assert k1 == k2


def test_make_key_differs_for_different_params():
    k1 = _make_key("whois", {"domain": "example.com"})
    k2 = _make_key("whois", {"domain": "outra.com"})
    assert k1 != k2


def test_make_key_differs_for_different_names():
    k1 = _make_key("whois", {"x": 1})
    k2 = _make_key("dns", {"x": 1})
    assert k1 != k2


def test_make_key_is_safe_for_filesystem():
    k = _make_key("a/b:c?", {"p": "v/with*special"})
    assert "/" not in k.replace("__", "")  # permite um separador `__`
    assert ":" not in k.replace("__", "")
    assert k.endswith(".cache.json")


# ── DiskCache ──────────────────────────────────────────────────────────


def test_set_and_get(cache):
    cache.set("test:key", {"value": 42}, ttl_seconds=60)
    assert cache.get("test:key") == {"value": 42}


def test_get_returns_none_when_missing(cache):
    assert cache.get("never:stored") is None


def test_get_returns_none_when_expired(cache):
    cache.set("expiring", "data", ttl_seconds=0.01)
    time.sleep(0.2)  # margem > relógio de baixa precisão do Windows
    assert cache.get("expiring") is None


def test_set_with_no_ttl_never_expires(cache):
    cache.set("forever", "data")
    # Sem TTL, fica para sempre
    assert cache.get("forever") == "data"


def test_set_overwrites_existing(cache):
    cache.set("k", "v1")
    cache.set("k", "v2")
    assert cache.get("k") == "v2"


def test_params_affect_key(cache):
    cache.set("query", "result-a", params={"q": "alpha"})
    cache.set("query", "result-b", params={"q": "beta"})
    assert cache.get("query", params={"q": "alpha"}) == "result-a"
    assert cache.get("query", params={"q": "beta"}) == "result-b"


def test_delete_returns_true_when_existed(cache):
    cache.set("k", "v")
    assert cache.delete("k") is True


def test_delete_returns_false_when_missing(cache):
    assert cache.delete("never") is False


def test_delete_then_get_returns_none(cache):
    cache.set("k", "v")
    cache.delete("k")
    assert cache.get("k") is None


def test_clear_removes_all(cache):
    cache.set("a", 1)
    cache.set("b", 2)
    cache.set("c", 3)
    removed = cache.clear()
    assert removed == 3
    assert cache.get("a") is None
    assert cache.get("b") is None
    assert cache.get("c") is None


def test_clear_on_empty_returns_zero(cache):
    assert cache.clear() == 0


def test_sweep_removes_expired_only(cache):
    cache.set("soon", "v", ttl_seconds=0.01)
    cache.set("later", "v", ttl_seconds=60)
    time.sleep(0.2)  # margem > relógio de baixa precisão do Windows
    removed = cache.sweep_expired()
    assert removed == 1
    assert cache.get("later") == "v"
    assert cache.get("soon") is None


def test_stats_reports_total(cache):
    cache.set("a", 1, ttl_seconds=60)
    cache.set("b", 2, ttl_seconds=0.01)
    time.sleep(0.2)  # margem > relógio de baixa precisão do Windows
    s = cache.stats()
    assert s["total"] == 2
    assert s["expired"] == 1
    assert s["size_bytes"] > 0
    assert s["cache_dir"].endswith("cache")


def test_stats_on_empty(cache):
    s = cache.stats()
    assert s == {"total": 0, "expired": 0, "size_bytes": 0, "cache_dir": s["cache_dir"]}


def test_corrupt_entry_treated_as_miss(cache, tmp_dir):
    """Um ficheiro corrompido deve ser tratado como cache miss, não crash."""
    cache_dir = os.path.join(tmp_dir, "cache")
    os.makedirs(cache_dir, exist_ok=True)
    with open(os.path.join(cache_dir, "bad.cache.json"), "w", encoding="utf-8") as f:
        f.write("{ this is not valid JSON")
    assert cache.get("bad") is None


def test_set_unicode_value(cache):
    cache.set("k", {"msg": "Olá ç ã 漢字 🔒"})
    assert cache.get("k")["msg"] == "Olá ç ã 漢字 🔒"


def test_set_nested_data(cache):
    data = {"items": [{"id": 1}, {"id": 2}], "meta": {"count": 2}}
    cache.set("nested", data)
    assert cache.get("nested") == data


def test_set_creates_cache_dir(tmp_dir, monkeypatch):
    nested = os.path.join(tmp_dir, "deep", "nested", "cache")
    monkeypatch.setenv("AIRCACHE_DIR", nested)
    c = DiskCache()
    c.set("k", "v")
    assert os.path.isdir(nested)
    assert c.get("k") == "v"


def test_threadsafe_basic(tmp_dir, monkeypatch):
    """Stress test simples: muitas escritas concorrentes não devem corromper."""
    import threading
    monkeypatch.setenv("AIRCACHE_DIR", os.path.join(tmp_dir, "cache"))
    c = DiskCache()

    def writer(i):
        for j in range(20):
            c.set(f"k{i}", j, ttl_seconds=60)

    threads = [threading.Thread(target=writer, args=(i,)) for i in range(5)]
    for t in threads: t.start()
    for t in threads: t.join()
    assert c.stats()["total"] == 5  # uma entrada por thread (sobrescrita)
