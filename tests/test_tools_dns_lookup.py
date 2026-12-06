"""Testes para tools_dns_lookup.py.

Estes testes NÃO fazem chamadas reais de rede. Para DNS real, use
ferramentas manuais (ex: python tools_dns_lookup.py example.com A)
ou marque com @pytest.mark.network.
"""

from __future__ import annotations

import json
from unittest.mock import patch, MagicMock

import pytest

from tools_dns_lookup import (
    DOH_ENDPOINTS,
    RECORD_TYPES,
    DnsRecord,
    _doh_query,
    _normalize_google_response,
    lookup,
    lookup_a,
    lookup_mx,
    lookup_ns,
    lookup_txt,
)


# ── Constantes ────────────────────────────────────────────────────────


def test_record_types_complete():
    assert {"A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA"} <= RECORD_TYPES


def test_doh_endpoints_https():
    for url in DOH_ENDPOINTS.values():
        assert url.startswith("https://")


# ── DnsRecord ─────────────────────────────────────────────────────────


def test_dnsrecord_to_dict():
    r = DnsRecord(name="example.com", type="A", data="1.2.3.4", ttl=300)
    d = r.to_dict()
    assert d == {"name": "example.com", "type": "A", "data": "1.2.3.4", "ttl": 300}


# ── _normalize_google_response ────────────────────────────────────────


def test_normalize_a_records():
    payload = {
        "Status": 0,
        "Answer": [
            {"name": "example.com.", "type": 1, "TTL": 300, "data": "93.184.216.34"},
            {"name": "example.com.", "type": 1, "TTL": 300, "data": "93.184.216.35"},
        ],
    }
    out = _normalize_google_response(payload, "example.com", "A")
    assert len(out) == 2
    assert out[0].data == "93.184.216.34"
    assert out[0].type == "A"


def test_normalize_mx_records():
    payload = {
        "Status": 0,
        "Answer": [
            {"name": "example.com.", "type": 15, "TTL": 300,
             "data": "10 mail.example.com."},
        ],
    }
    out = _normalize_google_response(payload, "example.com", "MX")
    assert len(out) == 1
    assert out[0].data == "10 mail.example.com."
    assert out[0].type == "MX"


def test_normalize_empty_answer():
    out = _normalize_google_response({"Status": 0, "Answer": []}, "x", "A")
    assert out == []


def test_normalize_filters_other_types():
    """Se a resposta tem A e MX, só processa o tipo pedido."""
    payload = {
        "Status": 0,
        "Answer": [
            {"name": "x.com.", "type": 1, "TTL": 300, "data": "1.2.3.4"},
            {"name": "x.com.", "type": 15, "TTL": 300, "data": "10 mx.x.com."},
        ],
    }
    out = _normalize_google_response(payload, "x.com", "A")
    assert len(out) == 1
    assert out[0].type == "A"


# ── _doh_query (com mocks) ─────────────────────────────────────────────


def test_doh_query_rejects_invalid_record_type():
    with pytest.raises(ValueError):
        _doh_query("example.com", "INVALID", "cloudflare", 1.0)


def test_doh_query_rejects_invalid_provider():
    with pytest.raises(ValueError):
        _doh_query("example.com", "A", "badprovider", 1.0)


def test_doh_query_makes_request():
    fake_response = MagicMock()
    fake_response.read.return_value = b'{"Status": 0, "Answer": []}'
    fake_response.__enter__ = lambda s: s
    fake_response.__exit__ = lambda s, *a: False

    with patch("urllib.request.urlopen", return_value=fake_response) as mock:
        result = _doh_query("example.com", "A", "cloudflare", 5.0)

    assert mock.called
    # Cloudflare passa name e type como query params
    called_url = mock.call_args[0][0].full_url
    assert "name=example.com" in called_url
    assert "type=A" in called_url
    assert result == {"Status": 0, "Answer": []}


# ── lookup (com mocks, sem rede) ──────────────────────────────────────


def _fake_urlopen_factory(payload):
    """Cria um factory que devolve sempre o mesmo payload."""
    def factory(*args, **kwargs):
        r = MagicMock()
        r.read.return_value = json.dumps(payload).encode("utf-8")
        r.__enter__ = lambda s: s
        r.__exit__ = lambda s, *a: False
        return r
    return factory


CLOUDFLARE_A_RESPONSE = {
    "Status": 0,
    "Answer": [
        {"name": "example.com.", "type": 1, "TTL": 300, "data": "93.184.216.34"},
    ],
}


def test_lookup_a_success():
    with patch("urllib.request.urlopen", _fake_urlopen_factory(CLOUDFLARE_A_RESPONSE)):
        with patch("tools_dns_lookup._get_cache", return_value=None):  # sem cache
            results = lookup("example.com", "A", use_cache=False)

    assert len(results) == 1
    assert results[0]["data"] == "93.184.216.34"
    assert results[0]["type"] == "A"
    assert results[0]["ttl"] == 300


def test_lookup_normalises_domain_case():
    """Domínio deve ser normalizado para minúsculas + sem trailing dot."""
    captured_url = []

    def factory(*args, **kwargs):
        captured_url.append(args[0].full_url)
        r = MagicMock()
        r.read.return_value = json.dumps(CLOUDFLARE_A_RESPONSE).encode("utf-8")
        r.__enter__ = lambda s: s
        r.__exit__ = lambda s, *a: False
        return r

    with patch("urllib.request.urlopen", side_effect=factory):
        with patch("tools_dns_lookup._get_cache", return_value=None):
            lookup("EXAMPLE.COM.", "A", use_cache=False)

    assert len(captured_url) == 1
    assert "name=example.com" in captured_url[0]  # lowercase, sem ponto


def test_lookup_rejects_empty_domain():
    with pytest.raises(ValueError):
        lookup("", "A")


def test_lookup_rejects_whitespace_domain():
    with pytest.raises(ValueError):
        lookup("   ", "A")


def test_lookup_rejects_invalid_type():
    with pytest.raises(ValueError):
        lookup("example.com", "BOGUS")


def test_lookup_returns_empty_list_when_no_answer():
    payload = {"Status": 0, "Answer": []}
    with patch("urllib.request.urlopen", _fake_urlopen_factory(payload)):
        with patch("tools_dns_lookup._get_cache", return_value=None):
            results = lookup("example.com", "A", use_cache=False)
    assert results == []


def test_lookup_uses_cache():
    """Se o cache tem o resultado, não deve chamar a rede."""
    cached_value = [{"name": "example.com", "type": "A", "data": "1.2.3.4", "ttl": 300}]
    fake_cache = MagicMock()
    fake_cache.get.return_value = cached_value

    with patch("urllib.request.urlopen") as mock:
        with patch("tools_dns_lookup._get_cache", return_value=fake_cache):
            results = lookup("example.com", "A")  # use_cache=True por defeito

    assert results == cached_value
    assert not mock.called  # rede não foi usada


def test_lookup_writes_to_cache_on_success():
    payload = {"Status": 0, "Answer": [
        {"name": "x.com.", "type": 1, "TTL": 60, "data": "1.1.1.1"}
    ]}
    fake_cache = MagicMock()
    fake_cache.get.return_value = None  # cache miss

    with patch("urllib.request.urlopen", _fake_urlopen_factory(payload)):
        with patch("tools_dns_lookup._get_cache", return_value=fake_cache):
            lookup("x.com", "A")

    assert fake_cache.set.called


def test_lookup_does_not_write_to_cache_on_failure():
    """Status != 0 (NXDOMAIN, etc) não deve poluir o cache."""
    payload = {"Status": 3, "Answer": []}  # NXDOMAIN
    fake_cache = MagicMock()
    fake_cache.get.return_value = None

    with patch("urllib.request.urlopen", _fake_urlopen_factory(payload)):
        with patch("tools_dns_lookup._get_cache", return_value=fake_cache):
            lookup("nx.example.com", "A")

    assert not fake_cache.set.called


# ── Wrappers convenientes ─────────────────────────────────────────────


def test_lookup_a_wrapper():
    fake_response = MagicMock()
    fake_response.read.return_value = json.dumps(CLOUDFLARE_A_RESPONSE).encode("utf-8")
    fake_response.__enter__ = lambda s: s
    fake_response.__exit__ = lambda s, *a: False

    with patch("urllib.request.urlopen", return_value=fake_response):
        with patch("tools_dns_lookup._get_cache", return_value=None):
            results = lookup_a("example.com", use_cache=False)

    assert results[0]["data"] == "93.184.216.34"


def test_lookup_mx_wrapper():
    payload = {"Status": 0, "Answer": [
        {"name": "x.com.", "type": 15, "TTL": 300, "data": "10 mx.x.com."}
    ]}
    fake_response = MagicMock()
    fake_response.read.return_value = json.dumps(payload).encode("utf-8")
    fake_response.__enter__ = lambda s: s
    fake_response.__exit__ = lambda s, *a: False

    with patch("urllib.request.urlopen", return_value=fake_response):
        with patch("tools_dns_lookup._get_cache", return_value=None):
            results = lookup_mx("x.com", use_cache=False)

    assert results[0]["type"] == "MX"
