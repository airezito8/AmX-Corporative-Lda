"""tools_subnet_calc.py — Calculadora CIDR/Sub-rede IPv4 e IPv6 sem dependências."""
from __future__ import annotations

import ipaddress
from typing import Any


def analyze_subnet(cidr: str, strict: bool = False) -> dict[str, Any]:
    """Analisa um endereço ou bloco CIDR (IPv4/IPv6) e devolve detalhes de rede."""
    raw = (cidr or "").strip()
    if not raw:
        raise ValueError("CIDR ou endereço IP vazio.")
    try:
        net = ipaddress.ip_network(raw, strict=strict)
    except ValueError as exc:
        raise ValueError(f"CIDR inválido '{raw}': {exc}") from exc

    is_v4 = net.version == 4
    total = net.num_addresses
    if is_v4 and net.prefixlen < 31:
        first_host = str(net.network_address + 1)
        last_host = str(net.broadcast_address - 1)
        usable = total - 2
    elif is_v4 and net.prefixlen == 31:
        first_host = str(net.network_address)
        last_host = str(net.broadcast_address)
        usable = 2
    else:
        first_host = str(net.network_address)
        last_host = str(net.broadcast_address)
        usable = total

    return {
        "cidr": str(net),
        "version": net.version,
        "network": str(net.network_address),
        "broadcast": str(net.broadcast_address) if is_v4 else None,
        "netmask": str(net.netmask),
        "hostmask": str(net.hostmask),
        "prefixlen": net.prefixlen,
        "total_addresses": total,
        "usable_hosts": usable,
        "first_host": first_host,
        "last_host": last_host,
        "is_private": net.is_private,
        "is_global": net.is_global,
        "is_multicast": net.is_multicast,
        "is_loopback": net.is_loopback,
    }


def ip_in_subnet(ip_str: str, cidr: str) -> bool:
    """Verifica se um endereço IP pertence ao bloco CIDR indicado."""
    ip_obj = ipaddress.ip_address((ip_str or "").strip())
    net = ipaddress.ip_network((cidr or "").strip(), strict=False)
    return ip_obj in net
