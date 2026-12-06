import pytest

from tools_subnet_calc import analyze_subnet, ip_in_subnet


def test_analyze_ipv4_slash_24():
    res = analyze_subnet("192.168.1.45/24")
    assert res["cidr"] == "192.168.1.0/24"
    assert res["network"] == "192.168.1.0"
    assert res["broadcast"] == "192.168.1.255"
    assert res["netmask"] == "255.255.255.0"
    assert res["usable_hosts"] == 254
    assert res["first_host"] == "192.168.1.1"
    assert res["last_host"] == "192.168.1.254"
    assert res["is_private"] is True


def test_analyze_ipv4_slash_31():
    res = analyze_subnet("10.0.0.0/31")
    assert res["usable_hosts"] == 2
    assert res["first_host"] == "10.0.0.0"
    assert res["last_host"] == "10.0.0.1"


def test_ip_in_subnet():
    assert ip_in_subnet("192.168.1.100", "192.168.1.0/24") is True
    assert ip_in_subnet("10.0.0.1", "192.168.1.0/24") is False


def test_invalid_cidr_raises():
    with pytest.raises(ValueError):
        analyze_subnet("999.999.999.999/24")
    with pytest.raises(ValueError):
        analyze_subnet("")
