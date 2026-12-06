from tools_browser_utils import inspect_security_headers, normalize_nav_url
from tools_ia_presets import estimate_tokens, export_thread_markdown


def test_normalize_nav_url():
    assert normalize_nav_url("example.com") == "https://example.com"
    assert normalize_nav_url("duckduckgo.onion/search") == "http://duckduckgo.onion/search"
    assert normalize_nav_url("http://127.0.0.1:8080") == "http://127.0.0.1:8080"
    assert normalize_nav_url("") == ""


def test_inspect_security_headers():
    res = inspect_security_headers({
        "Strict-Transport-Security": "max-age=31536000",
        "Content-Security-Policy": "default-src 'self'",
        "X-Frame-Options": "DENY",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "geolocation=()",
        "Server": "nginx",
    })
    assert res["score"] == 100
    assert res["grade"] == "A+"
    assert res["missing"] == []
    assert res["server"] == "nginx"


def test_estimate_tokens_and_export_markdown():
    est = estimate_tokens("Olá mundo")
    assert est["words"] == 2
    assert est["tokens"] >= 1

    md = export_thread_markdown("Teste", [
        {"role": "user", "content": "Olá"},
        {"role": "assistant", "content": "Viva!"},
    ])
    assert "# Teste" in md
    assert "## USER" in md
    assert "## ASSISTANT" in md
