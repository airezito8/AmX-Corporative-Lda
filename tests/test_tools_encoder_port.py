import pytest

from tools_encoder import decode_value, encode_all
from tools_port_ref import lookup_port


def test_encode_and_decode_roundtrip():
    res = encode_all("AmX")
    assert decode_value(res["base64"], "base64") == "AmX"
    assert decode_value(res["base32"], "base32") == "AmX"
    assert decode_value(res["hex"], "hex") == "AmX"
    assert decode_value(res["url"], "url") == "AmX"
    assert decode_value(res["rot13"], "rot13") == "AmX"


def test_lookup_port():
    info = lookup_port(443)
    assert info["service"] == "HTTPS"
    assert info["proto"] == "TCP"

    with pytest.raises(ValueError):
        lookup_port(70000)
