"""Testes para tools_user_agent.py."""

from __future__ import annotations

import random

import pytest

from tools_user_agent import (
    DEFAULT_POOL,
    UserAgent,
    UserAgentPool,
    build_headers,
)


# ── UserAgent dataclass ──────────────────────────────────────────────


def test_useragent_short_label_with_version():
    ua = UserAgent("x", "Chrome", "Windows", "desktop", "124.0")
    assert ua.short_label() == "Chrome 124.0"


def test_useragent_short_label_no_version():
    ua = UserAgent("x", "Firefox", "Linux", "desktop")
    assert ua.short_label() == "Firefox"


def test_useragent_is_hashable():
    """UserAgent é frozen=True → deve ser hashavel."""
    a = UserAgent("x", "Chrome", "Windows", "desktop")
    b = UserAgent("x", "Chrome", "Windows", "desktop")
    assert hash(a) == hash(b)
    assert {a, b} == {a}


# ── UserAgentPool ─────────────────────────────────────────────────────


def test_default_pool_not_empty():
    assert len(DEFAULT_POOL) >= 10


def test_pool_starts_with_default():
    p = UserAgentPool()
    assert len(p.all()) == len(DEFAULT_POOL)


def test_register_adds_ua():
    p = UserAgentPool(pool=[])
    custom = UserAgent("custom-ua", "Custom", "Other", "desktop")
    p.register(custom)
    assert len(p.all()) == 1
    assert p.all()[0].value == "custom-ua"


def test_register_rejects_non_us():
    p = UserAgentPool(pool=[])
    with pytest.raises(TypeError):
        p.register("not a UA object")


def test_filter_by_browser():
    p = UserAgentPool()
    chrome = p.filter(browser="Chrome")
    assert all(u.browser == "Chrome" for u in chrome)
    assert len(chrome) >= 1


def test_filter_by_os():
    p = UserAgentPool()
    windows = p.filter(os="Windows")
    assert all(u.os == "Windows" for u in windows)
    assert len(windows) >= 1


def test_filter_by_device():
    p = UserAgentPool()
    mobile = p.filter(device="mobile")
    assert all(u.device == "mobile" for u in mobile)
    assert len(mobile) >= 1


def test_filter_combined():
    p = UserAgentPool()
    matches = p.filter(browser="Chrome", os="Windows")
    assert all(u.browser == "Chrome" and u.os == "Windows" for u in matches)


def test_filter_exclude_browser():
    p = UserAgentPool()
    without_chrome = p.filter(exclude_browser="Chrome")
    assert all(u.browser != "Chrome" for u in without_chrome)


def test_filter_exclude_device():
    p = UserAgentPool()
    no_bots = p.filter(exclude_device="bot")
    assert all(u.device != "bot" for u in no_bots)


def test_random_returns_valid_ua():
    p = UserAgentPool()
    ua = p.random()
    assert isinstance(ua, UserAgent)
    assert ua.value in [u.value for u in DEFAULT_POOL]


def test_random_with_filter():
    p = UserAgentPool()
    ua = p.random(browser="Firefox")
    assert ua.browser == "Firefox"


def test_random_no_match_raises():
    p = UserAgentPool()
    with pytest.raises(ValueError):
        p.random(browser="NonExistentBrowser")


def test_random_records_usage():
    p = UserAgentPool()
    ua = p.random()
    s = p.stats()
    assert s[ua.value]["times_seen"] == 1


def test_random_variability():
    """Ao longo de muitas chamadas, vários UAs diferentes devem aparecer."""
    p = UserAgentPool()
    seen = set()
    for _ in range(100):
        seen.add(p.random().value)
    assert len(seen) >= 5  # em 100 calls esperamos pelo menos 5 diferentes


def test_weighted_respects_weights():
    p = UserAgentPool()
    chrome = p.weighted({"Chrome": 1000.0, "Firefox": 0.0001}, browser="Chrome")  # bias Chrome
    # Com pesos tendenciosos, deve tender para Chrome
    counts = {"Chrome": 0, "Firefox": 0}
    for _ in range(50):
        u = p.weighted({"Chrome": 1000.0, "Firefox": 0.0001})
        if u.browser in counts:
            counts[u.browser] += 1
    assert counts["Chrome"] >= counts["Firefox"]


def test_weighted_zero_total_raises():
    """Quando o peso do único browser presente é 0, deve levantar.

    Para garantir que só um browser está em jogo, filtramos por browser.
    """
    p = UserAgentPool()
    with pytest.raises(ValueError):
        p.weighted({"Chrome": 0}, browser="Chrome")


def test_stats_includes_all_pool():
    p = UserAgentPool()
    p.random()
    s = p.stats()
    assert len(s) == len(DEFAULT_POOL)
    # Uma entrada com times_seen > 0, as outras a 0
    seen_any = any(info["times_seen"] > 0 for info in s.values())
    assert seen_any


def test_clear_stats_resets_counters():
    p = UserAgentPool()
    p.random()
    p.clear_stats()
    s = p.stats()
    assert all(info["times_seen"] == 0 for info in s.values())


def test_pool_isolated_from_default():
    """UserAgentPool(pool=[]) não deve incluir DEFAULT_POOL."""
    p = UserAgentPool(pool=[])
    assert len(p.all()) == 0


# ── build_headers ─────────────────────────────────────────────────────


def test_build_headers_includes_ua():
    ua = DEFAULT_POOL[0]
    h = build_headers(ua)
    assert h["User-Agent"] == ua.value


def test_build_headers_default_accept_language():
    ua = DEFAULT_POOL[0]
    h = build_headers(ua)
    assert h["Accept-Language"] == "en-US,en;q=0.9"


def test_build_headers_custom_accept_language():
    ua = DEFAULT_POOL[0]
    h = build_headers(ua, accept_language="pt-PT,pt;q=0.9")
    assert h["Accept-Language"] == "pt-PT,pt;q=0.9"


def test_build_headers_has_expected_keys():
    h = build_headers(DEFAULT_POOL[0])
    for k in ["User-Agent", "Accept", "Accept-Language", "Accept-Encoding",
              "DNT", "Connection", "Upgrade-Insecure-Requests"]:
        assert k in h
