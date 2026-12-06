"""tools_osint_public.py — Ferramentas OSINT de Câmaras Públicas, Registos Públicos e Dorks."""
from __future__ import annotations

import urllib.parse
from typing import Any

PUBLIC_CAMERA_SOURCES: list[dict[str, str]] = [
    {"name": "Insecam (Câmaras Públicas)", "url": "http://www.insecam.org/en/bycountry/PT/", "category": "Câmaras IP"},
    {"name": "EarthCam (Webcams Mundiais)", "url": "https://www.earthcam.com/", "category": "Webcams"},
    {"name": "Windy Webcams (Meteorologia/Trânsito)", "url": "https://www.windy.com/-Webcams/webcams", "category": "Webcams"},
    {"name": "Shodan Webcams Query", "url": "https://www.shodan.io/search?query=webcam+has_screenshot%3Atrue", "category": "Shodan"},
]

PUBLIC_INFO_SOURCES: list[dict[str, str]] = [
    {"name": "Wayback Machine (Arquivo Web)", "url": "https://web.archive.org/", "category": "Arquivo"},
    {"name": "CRT.sh (Certificados SSL)", "url": "https://crt.sh/", "category": "Domínios"},
    {"name": "RDAP / WHOIS ICANN", "url": "https://lookup.icann.org/", "category": "Domínios"},
    {"name": "OpenStreetMap (Geolocalização)", "url": "https://www.openstreetmap.org/", "category": "Geo"},
]


def build_osint_dorks(target: str) -> dict[str, str]:
    """Gera dorks de pesquisa OSINT para um domínio, cidade ou alvo."""
    q = (target or "").strip()
    if not q:
        raise ValueError("Alvo vazio.")
    enc = urllib.parse.quote_plus(q)
    return {
        "google_docs": f"https://www.google.com/search?q=site:{enc}+filetype:pdf+OR+filetype:xlsx+OR+filetype:docx",
        "google_cams": f"https://www.google.com/search?q=inurl:%22view/view.shtml%22+OR+intitle:%22webcamXP%22+{enc}",
        "shodan": f"https://www.shodan.io/search?query={enc}",
        "crt_sh": f"https://crt.sh/?q={enc}",
        "wayback": f"https://web.archive.org/web/*/{enc}",
    }


def list_public_sources() -> dict[str, list[dict[str, str]]]:
    """Devolve as fontes de câmaras públicas e informações públicas."""
    return {
        "cameras": PUBLIC_CAMERA_SOURCES,
        "public_info": PUBLIC_INFO_SOURCES,
    }
