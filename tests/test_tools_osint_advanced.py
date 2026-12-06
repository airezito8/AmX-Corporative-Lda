import pytest

from airguard import BUILD_WATERMARK, verify_build_integrity
from tools_email_osint import check_email_osint
from tools_osint_public import build_osint_dorks, list_public_sources


def test_email_osint_offline():
    res = check_email_osint("Teste@Mailinator.com", offline=True)
    assert res["email"] == "teste@mailinator.com"
    assert res["is_disposable"] is True
    assert len(res["gravatar_md5"]) == 32

    with pytest.raises(ValueError):
        check_email_osint("invalido", offline=True)


def test_public_osint_sources_and_dorks():
    sources = list_public_sources()
    assert len(sources["cameras"]) >= 3
    assert len(sources["public_info"]) >= 3

    dorks = build_osint_dorks("example.com")
    assert "shodan" in dorks
    assert "crt_sh" in dorks


def test_airguard_integrity():
    info = verify_build_integrity()
    assert info["watermark"] == BUILD_WATERMARK
    assert len(info["sha256"]) == 64
    assert info["integrity_ok"] is True
