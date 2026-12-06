"""tools_port_ref.py — Referência rápida de portas TCP/UDP e notas de segurança."""
from __future__ import annotations

from typing import Any

COMMON_PORTS: dict[int, dict[str, str]] = {
    21: {"service": "FTP", "proto": "TCP", "risk": "Alto (texto limpo)", "note": "Preferir SFTP/FTPS"},
    22: {"service": "SSH", "proto": "TCP", "risk": "Médio", "note": "Usar chaves Ed25519 e desativar root"},
    23: {"service": "Telnet", "proto": "TCP", "risk": "Crítico (texto limpo)", "note": "Desativar e migrar para SSH"},
    25: {"service": "SMTP", "proto": "TCP", "risk": "Médio", "note": "Verificar SPF/DKIM/DMARC"},
    53: {"service": "DNS", "proto": "TCP/UDP", "risk": "Médio", "note": "Usar DoH/DoT para privacidade"},
    80: {"service": "HTTP", "proto": "TCP", "risk": "Médio (sem TLS)", "note": "Redirecionar para HTTPS (443)"},
    443: {"service": "HTTPS", "proto": "TCP", "risk": "Baixo", "note": "Validar TLS 1.2+ e HSTS"},
    445: {"service": "SMB", "proto": "TCP", "risk": "Alto", "note": "Nunca expor à internet"},
    3306: {"service": "MySQL", "proto": "TCP", "risk": "Alto", "note": "Restringir a localhost/VPN"},
    3389: {"service": "RDP", "proto": "TCP/UDP", "risk": "Alto", "note": "Usar NLA + VPN"},
    5432: {"service": "PostgreSQL", "proto": "TCP", "risk": "Alto", "note": "Restringir a localhost/VPN"},
    6379: {"service": "Redis", "proto": "TCP", "risk": "Crítico", "note": "Exige autenticação + bind local"},
    8080: {"service": "HTTP-Alt", "proto": "TCP", "risk": "Médio", "note": "Proxy/dev server"},
    9050: {"service": "Tor SOCKS5", "proto": "TCP", "risk": "Info", "note": "Proxy local Tor"},
    9051: {"service": "Tor Control", "proto": "TCP", "risk": "Info", "note": "ControlPort local Tor"},
}


def lookup_port(port: int) -> dict[str, Any]:
    """Devolve informação sobre uma porta TCP/UDP."""
    if not isinstance(port, int) or not (1 <= port <= 65535):
        raise ValueError("Porta inválida (1-65535).")
    info = COMMON_PORTS.get(port)
    if not info:
        return {"port": port, "service": "Desconhecido / Personalizado", "proto": "TCP/UDP", "risk": "Info", "note": "Sem entrada predefinida."}
    return {"port": port, **info}
