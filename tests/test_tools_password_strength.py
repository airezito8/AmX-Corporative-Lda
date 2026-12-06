"""Testes para tools_password_strength.py."""

from __future__ import annotations

import pytest

from tools_password_strength import (
    PasswordAnalysis,
    _alphabet_size,
    _crack_time_estimate,
    _detect_patterns,
    _entropy_from_length,
    _format_duration,
    analyze_password,
)


# ── Helpers internos ──────────────────────────────────────────────────


def test_alphabet_size_lowercase_only():
    assert _alphabet_size("abc") == 26


def test_alphabet_size_uppercase_only():
    assert _alphabet_size("ABC") == 26


def test_alphabet_size_digits_only():
    assert _alphabet_size("123") == 10


def test_alphabet_size_with_symbols():
    assert _alphabet_size("ab!") == 26 + 33


def test_alphabet_size_full():
    assert _alphabet_size("Aa1!") == 26 + 26 + 10 + 33


def test_alphabet_size_empty_is_1():
    """Vazio → 1 para evitar divisão por zero no cálculo de entropia."""
    assert _alphabet_size("") == 1


def test_entropy_increases_with_length():
    e1 = _entropy_from_length(8, 70)
    e2 = _entropy_from_length(16, 70)
    assert e2 > e1


def test_entropy_increases_with_alphabet():
    e1 = _entropy_from_length(8, 26)
    e2 = _entropy_from_length(8, 70)
    assert e2 > e1


def test_entropy_zero_for_empty():
    assert _entropy_from_length(0, 70) == 0.0


def test_format_duration_instant():
    assert _format_duration(0.5) == "instantâneo"


def test_format_duration_seconds():
    assert _format_duration(30) == "30 segundos"


def test_format_duration_years():
    assert "anos" in _format_duration(86400 * 365 * 5)


def test_format_duration_milions():
    assert "milhões" in _format_duration(86400 * 365 * 1e7)


# ── _detect_patterns ──────────────────────────────────────────────────


def test_detect_common_password():
    penalty, issues = _detect_patterns("password")
    assert penalty > 0.5
    assert any("comuns" in i for i in issues)


def test_detect_common_password_substring():
    penalty, issues = _detect_patterns("password123")
    assert penalty > 0.3
    assert any("substring" in i.lower() for i in issues)


def test_detect_year_pattern():
    penalty, issues = _detect_patterns("Aires1990")
    assert penalty > 0.3
    assert any("data" in i.lower() or "ano" in i.lower() for i in issues)


def test_detect_keyboard_sequence():
    penalty, issues = _detect_patterns("qwerty123")
    assert penalty > 0.5
    assert any("teclado" in i.lower() for i in issues)


def test_detect_repetition():
    penalty, issues = _detect_patterns("aaaaaa")
    assert penalty > 0.3
    assert any("repeti" in i.lower() for i in issues)


def test_detect_all_lowercase():
    penalty, issues = _detect_patterns("allowercase")
    assert penalty > 0.1


def test_detect_digits_only():
    penalty, issues = _detect_patterns("1234567890")
    assert penalty > 0.2


def test_detect_short_password():
    penalty, issues = _detect_patterns("Ab1")
    assert penalty > 0.3
    assert any("comprimento" in i.lower() for i in issues)


def test_detect_no_issues_strong_password():
    penalty, issues = _detect_patterns("X7#qL9!bV@zR3$")
    # Pode ter pequenas penalidades por capitalização, mas não críticas
    assert all("comum" not in i.lower() for i in issues)
    assert all("sequência" not in i.lower() for i in issues)


# ── analyze_password (função pública) ─────────────────────────────────


def test_strong_password_gets_high_score():
    r = analyze_password("X7#qL9!bV@zR3$kM2&pW5*")
    assert r["entropy"] > 80
    assert r["score"] >= 3.0
    assert r["qualitative"] in ("strong", "very-strong")


def test_weak_password_gets_low_score():
    r = analyze_password("123456")
    assert r["entropy"] < 30
    assert r["score"] <= 1.0
    assert r["qualitative"] in ("very-weak", "weak")


def test_common_password_gets_low_score():
    r = analyze_password("password")
    assert r["score"] <= 1.0
    assert len(r["issues"]) > 0


def test_analyze_returns_dict():
    r = analyze_password("anything")
    assert isinstance(r, dict)
    for k in ["password_length", "alphabet_size", "entropy", "pattern_penalty",
              "score", "qualitative", "issues", "crack_times"]:
        assert k in r


def test_analyze_unicode_password():
    """Password com caracteres não-ASCII não deve crashar."""
    r = analyze_password("Olá🔒Senha")
    assert r["password_length"] == len("Olá🔒Senha")
    assert r["entropy"] > 0


def test_analyze_empty_password():
    r = analyze_password("")
    assert r["entropy"] == 0
    assert r["score"] == 0
    assert r["qualitative"] == "very-weak"


def test_analyze_short_password_penalised():
    r = analyze_password("Ab1")
    assert any("comprimento" in i.lower() for i in r["issues"])


def test_crack_times_present_for_all_scenarios():
    r = analyze_password("X7#qL9!bV@zR3$")
    for scenario in ["online_throttled", "online_unthrottled",
                     "offline_slow_hash", "offline_fast_hash"]:
        assert any(scenario in k for k in r["crack_times"]), \
            f"Falta cenário: {scenario} em {list(r['crack_times'])}"


def test_entropy_higher_for_random_like():
    """Password aleatória tem mais entropia que 'password1'."""
    r_strong = analyze_password("X7#qL9!bV@zR3$kM2&pW5*zQ9$")
    r_weak = analyze_password("password1")
    assert r_strong["entropy"] > r_weak["entropy"]


def test_score_thresholds():
    """Verifica que os pontos de corte qualitativos fazem sentido."""
    r_very_weak = analyze_password("a")
    r_weak = analyze_password("password")
    r_fair = analyze_password("Aires1990")
    r_strong = analyze_password("X7#qL9!bV@zR3$")
    assert r_very_weak["score"] <= r_weak["score"]
    assert r_weak["score"] <= r_fair["score"]


def test_non_string_raises():
    with pytest.raises(TypeError):
        analyze_password(12345)


# ── PasswordAnalysis dataclass ──────────────────────────────────────


def test_passwordanalysis_to_dict():
    pa = PasswordAnalysis(
        password="x", length=1, alphabet_size=1, entropy_bits=0.0,
        pattern_penalty=0.0, final_score=0.0, qualitative="very-weak",
    )
    d = pa.to_dict()
    assert d["password_length"] == 1
    assert d["entropy"] == 0.0
