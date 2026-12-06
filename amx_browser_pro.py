#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
amx_browser_pro.py — Navegador Multi-Abas Clearweb & Tor (.onion) para AmX Corporative Lda
Inclui: SOCKS5 (sem DNS leak), HTTP/1.1+TLS em stdlib, motor de pesquisa estruturado
(DuckDuckGo HTML/Lite + Ahmia + Torch + Wikipedia fallback), links clicáveis na página,
validador Onion v3 e gestor Tor embutido com ControlPort.
"""

import base64
import datetime
import hashlib
import html as _html
import json
import os
import platform
import re
import shutil
import socket
import ssl
import struct
import subprocess
import tarfile
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
import zlib
from html.parser import HTMLParser
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

BG = "#05080d"
PANEL_BG = "#0b0f16"
SIDEBAR_BG = "#060a10"
ACCENT = "#00e5ff"
ACCENT_DIM = "#0a2e36"
TEXT = "#d8f8ff"
TEXT_DIM = "#5e7a85"
ERROR = "#ff3b5c"
BTN_BG = "#0e1620"
FONT_MONO = "Consolas"

NAV_HEADER_LIMIT = 65536
NAV_BODY_LIMIT = 3 * 1024 * 1024
NAV_VIEW_LIMIT = 400_000
NAV_TIMEOUT = 25
NAV_REDIRECT_LIMIT = 6
NAV_BOOTSTRAP_LIMIT = 90
NAV_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; rv:128.0) Gecko/20100101 Firefox/128.0"

SOCKS5_REPLIES = {
    0: "sucesso",
    1: "falha geral do servidor SOCKS",
    2: "ligação não permitida",
    3: "rede inacessível",
    4: "host inacessível",
    5: "ligação recusada",
    6: "TTL expirado",
    7: "comando não suportado",
    8: "tipo de endereço não suportado",
}

ONION_DIRECTORY = [
    ("🔍 Ahmia (Oficial .onion)", "http://juhanurmihxlp77nkq76byazcldy2hlmovfu2epvl5ankdibsot4csyd.onion"),
    ("🔍 Torch Search (.onion)", "http://xmh57jrknzkhv6y3ls3ubitzfqnkrwxhopf5aygthi7d6rplyvk3noyd.onion"),
    ("🦆 DuckDuckGo (.onion)", "https://duckduckgogg42xjoc72x3sjasowoarfbgcmvfimaftt6twagswzczad.onion"),
    ("🛡 Tor Project (.onion)", "http://2gzyxa5ihm7nsggfxnu52rck2vv4rvmdlkiu3zzui5du4xyclen53wid.onion"),
    ("📰 ProPublica (.onion)", "https://p53lf57bevgw2hf54ylonbu76h6l5ttsga3g5yov6n7k5y4x2p7k5ad.onion"),
    ("📰 The Guardian (.onion)", "https://guardian2zotagl6tmjucg3lrhxdk4dw3lhbqnkvvkyw4u4jkdiuj4yd.onion"),
    ("🔐 ProtonMail (.onion)", "https://protonmailrmez3lotccipshtkleegetolb73fuirgj7r4o4vfu7ozyd.onion"),
    ("🧅 Tor Check", "https://check.torproject.org/"),
    ("🔎 Ahmia (Clearnet)", "https://ahmia.fi/"),
]


def style_btn(btn):
    btn.configure(
        bg=BTN_BG, fg=ACCENT, activebackground=ACCENT_DIM, activeforeground=ACCENT,
        relief="flat", bd=0, font=(FONT_MONO, 8, "bold"), cursor="hand2",
        highlightthickness=1, highlightbackground=ACCENT_DIM,
    )


class FetchError(Exception):
    pass


class FetchCancelled(FetchError):
    pass


class Socks5Error(FetchError):
    pass


def _is_ip_literal(host: str) -> bool:
    for fam in (socket.AF_INET, socket.AF_INET6):
        try:
            socket.inet_pton(fam, host)
            return True
        except OSError:
            continue
    return False


def _recv_exact(sock, size: int) -> bytes:
    data = b""
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise Socks5Error("proxy fechou a ligação durante o handshake")
        data += chunk
    return data


def socks5_connect(proxy_host, proxy_port, dest_host, dest_port, timeout=NAV_TIMEOUT, username="", password=""):
    """Abre túnel SOCKS5 (RFC 1928/1929). Envia hostname ao proxy (sem DNS leak local)."""
    port = int(proxy_port)
    try:
        sock = socket.create_connection((proxy_host, port), timeout=timeout)
    except OSError as exc:
        raise Socks5Error(f"proxy {proxy_host}:{port} inacessível ({exc})") from None
    sock.settimeout(timeout)
    try:
        methods = b"\x00\x02" if username else b"\x00"
        sock.sendall(bytes([5, len(methods)]) + methods)
        greeting = _recv_exact(sock, 2)
        if greeting[0] != 5:
            raise Socks5Error(f"proxy não fala SOCKS5 (v{greeting[0]})")
        if greeting[1] == 0xFF:
            raise Socks5Error("proxy recusou métodos de autenticação")
        if greeting[1] == 2:
            u = username.encode("utf-8")[:255]
            p = password.encode("utf-8")[:255]
            sock.sendall(bytes([1, len(u)]) + u + bytes([len(p)]) + p)
            auth = _recv_exact(sock, 2)
            if auth[1] != 0:
                raise Socks5Error("autenticação SOCKS5 recusada")

        if not _is_ip_literal(dest_host):
            hb = dest_host.encode("idna")
            req = bytes([5, 1, 0, 3, len(hb)]) + hb
        elif ":" in dest_host:
            req = bytes([5, 1, 0, 4]) + socket.inet_pton(socket.AF_INET6, dest_host)
        else:
            req = bytes([5, 1, 0, 1]) + socket.inet_aton(dest_host)
        req += struct.pack(">H", int(dest_port))
        sock.sendall(req)

        rep = _recv_exact(sock, 4)
        if rep[1] != 0:
            raise Socks5Error(f"CONNECT {dest_host}:{dest_port} — {SOCKS5_REPLIES.get(rep[1], rep[1])}")
        atyp = rep[3]
        if atyp == 1:
            _recv_exact(sock, 4)
        elif atyp == 4:
            _recv_exact(sock, 16)
        elif atyp == 3:
            _recv_exact(sock, _recv_exact(sock, 1)[0])
        _recv_exact(sock, 2)
        return sock
    except Exception:
        try:
            sock.close()
        except OSError:
            pass
        raise


class SocketReader:
    def __init__(self, sock):
        self.sock = sock
        self.buf = b""

    def _fill(self):
        chunk = self.sock.recv(65536)
        if not chunk:
            return False
        self.buf += chunk
        return True

    def read_exact(self, size):
        while len(self.buf) < size:
            if not self._fill():
                raise FetchError("ligação fechada a meio do corpo")
        out = self.buf[:size]
        self.buf = self.buf[size:]
        return out

    def read_line(self, limit=8192):
        while b"\r\n" not in self.buf:
            if len(self.buf) > limit:
                raise FetchError("linha acima do limite")
            if not self._fill():
                raise FetchError("ligação fechada nos cabeçalhos")
        line, self.buf = self.buf.split(b"\r\n", 1)
        return line

    def read_to_eof(self, cap):
        while len(self.buf) < cap and self._fill():
            pass
        out = self.buf[:cap]
        self.buf = b""
        return out


class FetchedPage:
    def __init__(self, url, status, reason, headers, body, elapsed, via_tor):
        self.url = url
        self.status = status
        self.reason = reason
        self.headers = headers
        self.body = body
        self.elapsed = elapsed
        self.via_tor = via_tor

    def header(self, name, default=""):
        vals = self.headers.get(name.lower())
        return vals[0] if vals else default

    def text(self):
        charset = "utf-8"
        m = re.search(r"charset=([\w\-]+)", self.header("content-type"), re.IGNORECASE)
        if m:
            charset = m.group(1)
        try:
            return self.body.decode(charset, errors="replace")
        except LookupError:
            return self.body.decode("utf-8", errors="replace")

    def summary(self):
        return f"{self.status} {self.reason} · {len(self.body):,} B · {self.elapsed:.2f}s · {'via Tor 🧅' if self.via_tor else 'direto 🌐'}"


def _decompress(body, encoding):
    enc = (encoding or "").strip().lower()
    if not body or not enc or enc == "identity":
        return body
    if enc == "gzip":
        return zlib.decompress(body, 16 + zlib.MAX_WBITS)
    if enc == "deflate":
        try:
            return zlib.decompress(body)
        except zlib.error:
            return zlib.decompress(body, -zlib.MAX_WBITS)
    return body


def _read_chunked(reader, cap):
    out = bytearray()
    while True:
        line = reader.read_line().split(b";")[0].strip()
        if not line:
            raise FetchError("chunked sem tamanho")
        size = int(line, 16)
        if size == 0:
            break
        if len(out) + size > cap:
            raise FetchError("corpo acima do limite")
        out += reader.read_exact(size)
        reader.read_exact(2)
    return bytes(out)


def http_fetch(url, method="GET", post_body=None, use_tor=False, proxy=("127.0.0.1", 9050, "", ""),
               timeout=NAV_TIMEOUT, max_bytes=NAV_BODY_LIMIT, user_agent=NAV_USER_AGENT,
               cancel_event=None, extra_headers=None):
    """Cliente HTTP/1.1 próprio com suporte a GET/POST e túnel SOCKS5."""
    current = url
    cur_method = method
    cur_body = post_body
    for _ in range(NAV_REDIRECT_LIMIT + 1):
        if cancel_event is not None and cancel_event.is_set():
            raise FetchCancelled("cancelado")
        parsed = urllib.parse.urlparse(current)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise FetchError(f"URL inválido: {current}")
        host = parsed.hostname
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        path = (parsed.path or "/") + (("?" + parsed.query) if parsed.query else "")

        t0 = time.time()
        if use_tor:
            sock = socks5_connect(proxy[0], proxy[1], host, port, timeout, proxy[2], proxy[3])
        else:
            try:
                sock = socket.create_connection((host, port), timeout=timeout)
            except OSError as exc:
                raise FetchError(f"{host}:{port} inacessível ({exc})") from None
            sock.settimeout(timeout)

        try:
            if parsed.scheme == "https":
                ctx = ssl.create_default_context()
                if host.endswith(".onion"):
                    ctx.check_hostname = False
                    ctx.verify_mode = ssl.CERT_NONE
                sock = ctx.wrap_socket(sock, server_hostname=host)

            headers = {
                "Host": parsed.netloc,
                "User-Agent": user_agent,
                "Accept": "text/html,application/xhtml+xml,application/json,text/plain;q=0.9,*/*;q=0.8",
                "Accept-Language": "pt-PT,pt;q=0.9,en;q=0.8",
                "Accept-Encoding": "gzip, deflate",
                "Connection": "close",
            }
            payload_bytes = b""
            if cur_method == "POST" and cur_body is not None:
                payload_bytes = cur_body.encode("utf-8") if isinstance(cur_body, str) else cur_body
                headers["Content-Type"] = "application/x-www-form-urlencoded"
                headers["Content-Length"] = str(len(payload_bytes))
            if extra_headers:
                headers.update(extra_headers)

            raw_req = (f"{cur_method} {path} HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in headers.items()) + "\r\n").encode("latin-1", "replace")
            sock.sendall(raw_req + payload_bytes)

            reader = SocketReader(sock)
            status_line = reader.read_line().decode("iso-8859-1", errors="replace")
            parts = status_line.split(" ", 2)
            status = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0
            reason = parts[2] if len(parts) > 2 else ""

            resp_hdrs = {}
            hdr_bytes = 0
            while True:
                ln = reader.read_line()
                if not ln:
                    break
                hdr_bytes += len(ln)
                if hdr_bytes > NAV_HEADER_LIMIT:
                    raise FetchError("cabeçalhos acima do limite")
                k, _, v = ln.decode("iso-8859-1", errors="replace").partition(":")
                if _:
                    resp_hdrs.setdefault(k.strip().lower(), []).append(v.strip())

            if status in (301, 302, 303, 307, 308):
                loc = resp_hdrs.get("location", [""])[0]
                if not loc:
                    raise FetchError(f"HTTP {status} sem Location")
                current = urllib.parse.urljoin(current, loc)
                if status in (301, 302, 303):
                    cur_method = "GET"
                    cur_body = None
                continue

            te = (resp_hdrs.get("transfer-encoding", [""])[0] or "").lower()
            if "chunked" in te:
                body = _read_chunked(reader, max_bytes)
            else:
                cl = resp_hdrs.get("content-length", [""])[0]
                if cl.isdigit():
                    n = int(cl)
                    if n > max_bytes:
                        raise FetchError(f"corpo {n}B acima do limite")
                    body = reader.read_exact(n) if n else b""
                else:
                    body = reader.read_to_eof(max_bytes)

            body = _decompress(body, resp_hdrs.get("content-encoding", [""])[0])
            return FetchedPage(current, status, reason, resp_hdrs, body, time.time() - t0, use_tor)
        finally:
            try:
                sock.close()
            except OSError:
                pass
    raise FetchError("demasiados redirecionamentos")


# ── Validação .onion v3 ────────────────────────────────────────────────────

ONION_V3_RE = re.compile(r"^[a-z2-7]{56}\.onion$")
ONION_V2_RE = re.compile(r"^[a-z2-7]{16}\.onion$")


def onion_host(url_or_host: str) -> str:
    c = (url_or_host or "").strip().lower()
    if "://" in c:
        c = urllib.parse.urlparse(c).hostname or ""
    c = c.split("/")[0].split("?")[0].split(":")[0]
    return c if c.endswith(".onion") else ""


def onion_v3_check(address: str):
    host = onion_host(address)
    if not host:
        return False, "não é endereço .onion"
    if ONION_V2_RE.match(host):
        return False, "onion v2 (16 chars) foi descontinuado em 2021"
    if not ONION_V3_RE.match(host):
        return False, "formato inválido: esperados 56 chars base32 + .onion"
    lbl = host[:-6].upper()
    pad = "=" * ((8 - len(lbl) % 8) % 8)
    try:
        raw = base64.b32decode(lbl + pad)
    except Exception:
        return False, "base32 inválido"
    if len(raw) != 35 or raw[34] != 3:
        return False, "estrutura v3 inválida"
    expect = hashlib.sha3_256(b".onion checksum" + raw[:32] + b"\x03").digest()[:2]
    if raw[32:34] != expect:
        return False, "checksum não confere (endereço corrompido)"
    return True, "onion v3 válido ✓"


# ── Parsers HTML (Páginas + Motores de Pesquisa) ──────────────────────────

class RichHTMLParser(HTMLParser):
    """Extrai título, segmentos estruturados (texto + links inline clicáveis) e lista de URLs."""

    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "section", "article", "pre", "blockquote", "hr"}
    SKIP = {"script", "style", "noscript", "svg", "template"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.tokens = []  # lista de ("text"|"heading"|"link"|"nl", texto, href)
        self.links = []
        self._in_title = False
        self._skip = 0
        self._href = None
        self._anchor = []
        self._in_h = False

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag in self.SKIP:
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag in ("h1", "h2", "h3"):
            self._in_h = True
            self.tokens.append(("nl", "\n", ""))
        elif tag == "a":
            self._href = d.get("href")
            self._anchor = []
        elif tag in self.BLOCK:
            self.tokens.append(("nl", "\n", ""))

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self._skip = max(0, self._skip - 1)
        elif tag == "title":
            self._in_title = False
        elif tag in ("h1", "h2", "h3"):
            self._in_h = False
            self.tokens.append(("nl", "\n", ""))
        elif tag == "a":
            if self._href:
                lbl = " ".join("".join(self._anchor).split()) or self._href
                self.tokens.append(("link", lbl[:120], self._href))
                self.tokens.append(("text", " ", ""))
                self.links.append((lbl[:100], self._href))
            self._href = None
            self._anchor = []
        elif tag in self.BLOCK:
            self.tokens.append(("nl", "\n", ""))

    def handle_data(self, data):
        if self._skip:
            return
        if self._in_title:
            self.title += data
            return
        txt = " ".join(data.split())
        if not txt:
            return
        if self._href is not None:
            self._anchor.append(txt + " ")
        elif self._in_h:
            self.tokens.append(("heading", txt + " ", ""))
        else:
            self.tokens.append(("text", txt + " ", ""))


def parse_html_rich(document: str):
    p = RichHTMLParser()
    try:
        p.feed(document or "")
        p.close()
    except Exception:
        return "", [("text", (document or "")[:20000], "")], []
    return p.title.strip(), p.tokens, p.links


def _decode_ddg_url(href: str) -> str:
    if href.startswith("//"):
        href = "https:" + href
    parsed = urllib.parse.urlparse(href)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        qs = urllib.parse.parse_qs(parsed.query)
        if "uddg" in qs and qs["uddg"]:
            return qs["uddg"][0]
    return href


class DDGHTMLSearchParser(HTMLParser):
    """Extrai resultados reais de html.duckduckgo.com/html/ e lite.duckduckgo.com/lite/."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.results = []
        self._cur = None
        self._mode = ""  # title | snippet
        self._buf = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        cls = d.get("class", "")
        if tag == "a" and ("result__a" in cls or "result-link" in cls):
            href = _decode_ddg_url(d.get("href", ""))
            self._cur = {"title": "", "url": href, "snippet": ""}
            self._mode = "title"
            self._buf = []
        elif ("result__snippet" in cls or "result-snippet" in cls) and self._cur is not None:
            self._mode = "snippet"
            self._buf = []

    def handle_endtag(self, tag):
        if self._mode == "title" and tag == "a" and self._cur is not None:
            self._cur["title"] = " ".join("".join(self._buf).split())
            self._mode = ""
            if self._cur["url"].startswith(("http://", "https://")):
                self.results.append(self._cur)
        elif self._mode == "snippet" and tag in ("a", "div", "td", "span") and self._cur is not None:
            self._cur["snippet"] = " ".join("".join(self._buf).split())
            self._mode = ""

    def handle_data(self, data):
        if self._mode:
            self._buf.append(data)


class AhmiaSearchParser(HTMLParser):
    """Extrai resultados estruturados (Título + URL .onion + Descrição) do Ahmia."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.results = []
        self._in_li = False
        self._cur = None
        self._mode = ""
        self._buf = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        cls = d.get("class", "")
        if tag == "li" and "result" in cls:
            self._in_li = True
            self._cur = {"title": "", "url": "", "snippet": ""}
        elif self._in_li and tag == "a" and not self._cur["title"]:
            href = d.get("href", "")
            if "redirect_url=" in href:
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                href = (qs.get("redirect_url") or [href])[0]
            self._cur["url"] = href
            self._mode = "title"
            self._buf = []
        elif self._in_li and tag == "p":
            self._mode = "snippet"
            self._buf = []
        elif self._in_li and tag == "cite":
            self._mode = "cite"
            self._buf = []

    def handle_endtag(self, tag):
        if self._in_li and tag == "a" and self._mode == "title":
            self._cur["title"] = " ".join("".join(self._buf).split())
            self._mode = ""
        elif self._in_li and tag == "p" and self._mode == "snippet":
            self._cur["snippet"] = " ".join("".join(self._buf).split())
            self._mode = ""
        elif self._in_li and tag == "cite" and self._mode == "cite":
            cite_u = " ".join("".join(self._buf).split()).strip()
            if cite_u and not cite_u.startswith("http"):
                cite_u = "http://" + cite_u
            if onion_host(cite_u):
                self._cur["url"] = cite_u
            self._mode = ""
        elif self._in_li and tag == "li":
            self._in_li = False
            if self._cur and self._cur.get("url"):
                self.results.append(self._cur)
            self._cur = None

    def handle_data(self, data):
        if self._mode:
            self._buf.append(data)


def run_web_search(query: str, use_tor: bool, proxy: tuple, ua: str, cancel_event=None):
    """Pesquisa Clearweb real: DuckDuckGo HTML -> DuckDuckGo Lite -> Wikipedia OpenSearch."""
    q = urllib.parse.quote_plus(query.strip())

    # 1) DuckDuckGo HTML (sem JS)
    for url in (f"https://html.duckduckgo.com/html/?q={q}", f"https://lite.duckduckgo.com/lite/?q={q}"):
        try:
            page = http_fetch(
                url, use_tor=use_tor, proxy=proxy, timeout=20, user_agent=ua,
                cancel_event=cancel_event, extra_headers={"Referer": "https://html.duckduckgo.com/"},
            )
            if page.status == 200:
                p = DDGHTMLSearchParser()
                p.feed(page.text())
                if p.results:
                    return "DuckDuckGo", page.url, p.results, page.via_tor
        except FetchCancelled:
            raise
        except Exception:
            continue

    # 2) Fallback Wikipedia OpenSearch JSON (sempre fiável, sem CAPTCHA)
    for lang in ("pt", "en"):
        try:
            wurl = f"https://{lang}.wikipedia.org/w/api.php?action=opensearch&search={urllib.parse.quote(query)}&limit=12&namespace=0&format=json"
            page = http_fetch(wurl, use_tor=use_tor, proxy=proxy, timeout=15, user_agent=ua, cancel_event=cancel_event)
            arr = json.loads(page.text())
            if isinstance(arr, list) and len(arr) >= 4:
                titles, descs, links = arr[1], arr[2], arr[3]
                res = [
                    {"title": t, "url": u, "snippet": d or f"Artigo Wikipedia ({lang.upper()})"}
                    for t, d, u in zip(titles, descs, links)
                ]
                if res:
                    return f"Wikipedia ({lang.upper()})", wurl, res, page.via_tor
        except FetchCancelled:
            raise
        except Exception:
            continue

    return "Pesquisa", "", [], use_tor


def run_onion_search(query: str, use_tor: bool, proxy: tuple, ua: str, cancel_event=None):
    """Pesquisa na Rede Onion: Ahmia (.onion se Tor ligado, ou ahmia.fi) + fallback Torch."""
    q = urllib.parse.quote_plus(query.strip())
    targets = []
    if use_tor:
        targets.append(("Ahmia Onion", f"http://juhanurmihxlp77nkq76byazcldy2hlmovfu2epvl5ankdibsot4csyd.onion/search/?q={q}", True))
        targets.append(("Ahmia via Tor", f"https://ahmia.fi/search/?q={q}", True))
        targets.append(("Torch Onion", f"http://xmh57jrknzkhv6y3ls3ubitzfqnkrwxhopf5aygthi7d6rplyvk3noyd.onion/cgi-bin/omega/omega?P={q}", True))
    else:
        targets.append(("Ahmia Clearnet", f"https://ahmia.fi/search/?q={q}", False))

    for engine, url, tor_flag in targets:
        try:
            page = http_fetch(url, use_tor=tor_flag, proxy=proxy, timeout=35 if tor_flag else 15, user_agent=ua, cancel_event=cancel_event)
            html_txt = page.text()
            if "ahmia" in engine.lower():
                ap = AhmiaSearchParser()
                ap.feed(html_txt)
                if ap.results:
                    return engine, page.url, ap.results, tor_flag
            # Fallback genérico para Torch ou mudanças de layout
            _t, _toks, links = parse_html_rich(html_txt)
            seen = set()
            res = []
            for lbl, href in links:
                absu = urllib.parse.urljoin(page.url, href)
                if onion_host(absu) and absu not in seen:
                    seen.add(absu)
                    res.append({"title": lbl or absu, "url": absu, "snippet": "Serviço oculto .onion"})
            if res:
                return engine, page.url, res[:50], tor_flag
        except FetchCancelled:
            raise
        except Exception:
            continue

    return "Onion Search", "", [], use_tor


# ── Serviço Tor Embutido ──────────────────────────────────────────────────

class TorService:
    def __init__(self, base_dir):
        self.base_dir = base_dir
        self.tor_dir = os.path.join(base_dir, "tor_embedded")
        self.data_dir = os.path.join(self.tor_dir, "data")
        self.bin_dir = os.path.join(self.tor_dir, "bin")
        self.torrc_path = os.path.join(self.tor_dir, "torrc")
        self.log_path = os.path.join(self.tor_dir, "tor.log")
        self.cookie_path = os.path.join(self.data_dir, "control_auth_cookie")
        self.process = None
        self.tor_binary = None
        self.socks_port = 9050
        self.control_port = 9051
        for d in (self.tor_dir, self.data_dir, self.bin_dir):
            os.makedirs(d, exist_ok=True)
        self.find_binary()

    def binary_name(self):
        return "tor.exe" if platform.system() == "Windows" else "tor"

    def find_binary(self):
        name = self.binary_name()
        candidates = [
            os.path.join(self.bin_dir, name),
            os.path.join(self.tor_dir, name),
            os.path.join(self.tor_dir, "Tor", name),
            shutil.which("tor"),
            shutil.which("tor.exe"),
        ]
        if platform.system() == "Windows":
            candidates += [
                os.path.expandvars(r"%USERPROFILE%\Desktop\Tor Browser\Browser\TorBrowser\Tor\tor.exe"),
                r"C:\Program Files\Tor Browser\Browser\TorBrowser\Tor\tor.exe",
            ]
        else:
            candidates += ["/usr/bin/tor", "/usr/sbin/tor", "/opt/homebrew/bin/tor"]
        for c in candidates:
            if c and os.path.isfile(c):
                self.tor_binary = c
                return c
        self.tor_binary = None
        return None

    def is_installed(self):
        return bool(self.tor_binary and os.path.isfile(self.tor_binary))

    def port_open(self, port, host="127.0.0.1", timeout=0.6):
        try:
            with socket.create_connection((host, int(port)), timeout=timeout):
                return True
        except OSError:
            return False

    def is_running(self):
        if self.process is not None and self.process.poll() is None:
            return True
        return self.port_open(self.socks_port) or self.port_open(9150)

    def write_torrc(self, socks_port=9050, control_port=9051):
        lines = [
            f"SocksPort {socks_port}",
            f"ControlPort {control_port}",
            "CookieAuthentication 1",
            f"CookieAuthFile {self.cookie_path}",
            f"DataDirectory {self.data_dir}",
            f"Log notice file {self.log_path}",
            "ClientOnly 1",
            "AvoidDiskWrites 1",
        ]
        self.socks_port = int(socks_port)
        self.control_port = int(control_port)
        with open(self.torrc_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    def bootstrap_progress(self):
        if not os.path.exists(self.log_path):
            return None
        try:
            with open(self.log_path, "r", encoding="utf-8", errors="replace") as f:
                tail = f.read()[-20000:]
            m = re.findall(r"Bootstrapped (\d+)%", tail)
            return int(m[-1]) if m else None
        except OSError:
            return None

    def log_tail(self, lines=120):
        if not os.path.exists(self.log_path):
            return "[sem tor.log ainda]"
        try:
            with open(self.log_path, "r", encoding="utf-8", errors="replace") as f:
                return "".join(f.readlines()[-lines:])
        except OSError as exc:
            return str(exc)

    def start(self, socks_port=9050, control_port=9051, progress=None):
        self.find_binary()
        if not self.is_installed():
            return False, "Binário Tor não encontrado. Clica em 'BAIXAR TOR BUNDLE'."
        if self.port_open(socks_port):
            self.socks_port = int(socks_port)
            return True, f"Proxy SOCKS já ativo em 127.0.0.1:{socks_port}"
        if self.port_open(9150):
            self.socks_port = 9150
            return True, "Tor Browser detetado na porta 9150"

        self.write_torrc(socks_port, control_port)
        try:
            if os.path.exists(self.log_path):
                os.remove(self.log_path)
        except OSError:
            pass

        kwargs = {"cwd": self.tor_dir, "stdout": subprocess.DEVNULL, "stderr": subprocess.STDOUT}
        if platform.system() == "Windows":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.process = subprocess.Popen([self.tor_binary, "-f", self.torrc_path], **kwargs)

        deadline = time.time() + NAV_BOOTSTRAP_LIMIT
        while time.time() < deadline:
            if self.process.poll() is not None:
                return False, f"Tor fechou ({self.process.returncode}).\n{self.log_tail(15)}"
            pct = self.bootstrap_progress()
            if progress:
                progress(pct)
            if pct is not None and pct >= 100 and self.port_open(socks_port):
                return True, f"Tor pronto (SOCKS 127.0.0.1:{socks_port})"
            time.sleep(1.0)
        self.stop()
        return False, "Bootstrap expirou (90s)."

    def stop(self):
        if self.process is None:
            return True, "Sem processo próprio."
        try:
            self.process.terminate()
            self.process.wait(timeout=5)
        except Exception:
            try:
                self.process.kill()
            except Exception:
                pass
        self.process = None
        return True, "Tor parado."

    def control(self, command, timeout=5.0):
        with socket.create_connection(("127.0.0.1", self.control_port), timeout=timeout) as sock:
            sock.sendall(b"PROTOCOLINFO 1\r\n")
            info = sock.recv(4096).decode("utf-8", "replace")
            cpath = self.cookie_path
            m = re.search(r'COOKIEFILE="([^"]+)"', info)
            if m:
                cpath = m.group(1)
            auth = 'AUTHENTICATE ""'
            if "COOKIE" in info and os.path.exists(cpath):
                with open(cpath, "rb") as f:
                    auth = "AUTHENTICATE " + f.read(32).hex()
            sock.sendall((auth + "\r\n").encode("ascii"))
            rep = sock.recv(4096).decode("utf-8", "replace")
            if rep.startswith("515"):
                raise FetchError(rep.strip())
            sock.sendall((command + "\r\n").encode("ascii"))
            out = []
            while True:
                chunk = sock.recv(4096).decode("utf-8", "replace")
                if not chunk:
                    break
                out.append(chunk)
                if re.search(r"^250 OK\r?$", chunk, re.MULTILINE):
                    break
            return "".join(out)

    def new_identity(self):
        rep = self.control("SIGNAL NEWNYM")
        return ("250 OK" in rep), ("Novo circuito pedido (NEWNYM)." if "250 OK" in rep else rep[:120])

    def _latest_versions(self):
        """Obtém dinamicamente as versões estáveis recentes em dist.torproject.org."""
        versions = []
        try:
            req = urllib.request.Request("https://dist.torproject.org/torbrowser/", headers={"User-Agent": "AMX-Tor/2.0"})
            with urllib.request.urlopen(req, timeout=10) as r:
                html_txt = r.read().decode("utf-8", "replace")
            for m in re.findall(r'href="(\d+\.\d+(?:\.\d+)?)/"', html_txt):
                versions.append(m)
            versions.sort(key=lambda s: [int(x) for x in s.split(".")], reverse=True)
        except Exception:
            pass
        for fb in ("16.0.3", "15.0.24", "15.0.17", "14.5.7"):
            if fb not in versions:
                versions.append(fb)
        return versions[:5]

    def download_bundle(self, progress=None):
        arch = "aarch64" if platform.machine().lower() in ("arm64", "aarch64") else "x86_64"
        sys_slug = "windows" if platform.system() == "Windows" else ("macos" if platform.system() == "Darwin" else "linux")
        archive = os.path.join(self.tor_dir, "tor-expert-bundle.tar.gz")
        last_err = ""
        for ver in self._latest_versions():
            fname = f"tor-expert-bundle-{sys_slug}-{arch}-{ver}.tar.gz"
            for base in ("https://dist.torproject.org/torbrowser", "https://archive.torproject.org/tor-package-archive/torbrowser"):
                url = f"{base}/{ver}/{fname}"
                try:
                    if progress:
                        progress(f"a descarregar {fname}...")
                    req = urllib.request.Request(url, headers={"User-Agent": "AMX-Tor/2.0"})
                    with urllib.request.urlopen(req, timeout=60) as r, open(archive, "wb") as f:
                        total = int(r.headers.get("Content-Length") or 0)
                        done = 0
                        while True:
                            chunk = r.read(65536)
                            if not chunk:
                                break
                            f.write(chunk)
                            done += len(chunk)
                            if progress and total:
                                progress(f"{ver}: {done * 100 // total}%")
                    if progress:
                        progress("a extrair...")
                    with tarfile.open(archive, "r:gz") as tar:
                        for mem in tar.getmembers():
                            nm = mem.name.replace("\\", "/")
                            if nm.startswith("/") or ".." in nm.split("/") or mem.issym() or mem.islnk():
                                continue
                            tar.extract(mem, path=self.tor_dir)
                    os.remove(archive)
                    name = self.binary_name()
                    for root, _d, files in os.walk(self.tor_dir):
                        if name in files:
                            dst = os.path.join(self.bin_dir, name)
                            src = os.path.join(root, name)
                            if os.path.abspath(src) != os.path.abspath(dst):
                                shutil.copy2(src, dst)
                            if platform.system() != "Windows":
                                os.chmod(dst, 0o755)
                            self.find_binary()
                            return True, f"Tor {ver} instalado em {dst}"
                except Exception as exc:
                    last_err = str(exc)
        return False, f"Falha ao baixar bundle: {last_err}"


# ── Widget Principal do Navegador Multi-Abas ──────────────────────────────

class BrowserProWidget(tk.Frame):
    HOME = "https://check.torproject.org/"

    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.tor = TorService(BASE_DIR)
        self.bookmarks_file = os.path.join(BASE_DIR, "navegador_bookmarks.json")
        self.bookmarks = self._load_json(self.bookmarks_file, [])

        self.tabs = []  # lista de dicts por separador
        self.active_tab_idx = -1
        self._busy = False
        self._cancel = threading.Event()
        self._link_counter = 0

        self.url_var = tk.StringVar(value=self.HOME)
        self.search_scope_var = tk.StringVar(value="Auto (Web / .onion)")
        self.tor_enabled = tk.BooleanVar(value=False)
        self.private_mode = tk.BooleanVar(value=True)
        self.ua_var = tk.StringVar(value=NAV_USER_AGENT)
        self.socks_port_var = tk.StringVar(value=str(self.tor.socks_port))
        self.tor_state_var = tk.StringVar(value="Tor: a verificar...")
        self.status_var = tk.StringVar(value="Pronto.")

        self._build_top_bar()
        self._build_tabs_bar()

        style = ttk.Style()
        style.theme_use("default")
        style.configure("Brw.TNotebook", background=BG, borderwidth=0)
        style.configure("Brw.TNotebook.Tab", background=BTN_BG, foreground=TEXT_DIM, padding=[10, 6], font=(FONT_MONO, 8, "bold"))
        style.map("Brw.TNotebook.Tab", background=[("selected", ACCENT_DIM)], foreground=[("selected", ACCENT)])

        self.main_nb = ttk.Notebook(self, style="Brw.TNotebook")
        self.main_nb.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        self.tab_view = tk.Frame(self.main_nb, bg=BG)
        self.tab_onion = tk.Frame(self.main_nb, bg=BG)
        self.tab_tor = tk.Frame(self.main_nb, bg=BG)
        self.tab_bookmarks = tk.Frame(self.main_nb, bg=BG)

        self.main_nb.add(self.tab_view, text=" 🌐 NAVEGADOR & PESQUISA ")
        self.main_nb.add(self.tab_onion, text=" 🧅 PESQUISA ONION & DIRETÓRIO ")
        self.main_nb.add(self.tab_tor, text=" 🔧 TOR EMBUTIDO & FUGA IP ")
        self.main_nb.add(self.tab_bookmarks, text=" 📑 MARCADORES ")

        self._build_browser_view()
        self._build_onion_tab()
        self._build_tor_tab()
        self._build_bookmarks_tab()

        self.new_tab(url=self.HOME, load_now=False)
        self.after(400, self.refresh_tor_state)

    @staticmethod
    def _load_json(path, default):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default

    @staticmethod
    def _save_json(path, data):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    # ── Barra de Navegação e Pesquisa ──────────────────────────────────────

    def _build_top_bar(self):
        bar = tk.Frame(self, bg=PANEL_BG, highlightthickness=1, highlightbackground=ACCENT_DIM)
        bar.pack(fill="x", padx=12, pady=(8, 4), ipady=5)

        for txt, cmd in (("◀", self.go_back), ("▶", self.go_forward), ("↻", self.reload), ("⌂", lambda: self.navigate(self.HOME))):
            b = tk.Button(bar, text=txt, command=cmd, width=3)
            b.pack(side="left", padx=2)
            style_btn(b)

        self.url_entry = tk.Entry(
            bar, textvariable=self.url_var, bg=BG, fg=TEXT, insertbackground=ACCENT,
            font=(FONT_MONO, 10), relief="flat", highlightthickness=1, highlightbackground=ACCENT_DIM,
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=6, ipady=5)
        self.url_entry.bind("<Return>", lambda _e: self.navigate())

        ttk.Combobox(
            bar, textvariable=self.search_scope_var,
            values=["Auto (Web / .onion)", "Pesquisa Web (DDG)", "Pesquisa Onion (Ahmia)"],
            state="readonly", width=21, font=(FONT_MONO, 8),
        ).pack(side="left", padx=4)

        for txt, cmd in [
            ("IR / PESQUISAR", self.navigate),
            ("STOP", self.cancel_load),
            ("🔒 HEADERS", self._inspect_headers),
            ("★", self.add_bookmark),
            ("🌐 EXT", lambda: webbrowser.open(self.url_var.get().strip())),
        ]:
            b = tk.Button(bar, text=txt, command=cmd)
            b.pack(side="left", padx=2, ipady=4, ipadx=6)
            style_btn(b)

        tk.Checkbutton(
            bar, text="🧅 TOR", variable=self.tor_enabled, command=self._on_tor_toggle,
            bg=PANEL_BG, fg="#ff5c8a", selectcolor=BG, activebackground=PANEL_BG, font=(FONT_MONO, 8, "bold"),
        ).pack(side="left", padx=6)

        st = tk.Frame(self, bg=BG)
        st.pack(fill="x", padx=12, pady=(0, 4))
        tk.Label(st, textvariable=self.tor_state_var, bg=BG, fg="#ffb700", font=(FONT_MONO, 8, "bold")).pack(side="left")
        tk.Label(st, textvariable=self.status_var, bg=BG, fg=TEXT_DIM, font=(FONT_MONO, 8)).pack(side="right")

    def _build_tabs_bar(self):
        self.tabs_bar = tk.Frame(self, bg=BG)
        self.tabs_bar.pack(fill="x", padx=12, pady=(0, 4))

    def _render_tabs_bar(self):
        for w in self.tabs_bar.winfo_children():
            w.destroy()
        for idx, t in enumerate(self.tabs):
            active = (idx == self.active_tab_idx)
            f = tk.Frame(self.tabs_bar, bg=ACCENT_DIM if active else PANEL_BG)
            f.pack(side="left", padx=(0, 4))
            lbl = (t.get("title") or "Nova Aba")[:22]
            b = tk.Button(
                f, text=lbl, command=lambda i=idx: self.select_tab(i),
                bg=ACCENT_DIM if active else PANEL_BG, fg=ACCENT if active else TEXT_DIM,
                relief="flat", bd=0, font=(FONT_MONO, 8, "bold"), padx=8, pady=3, cursor="hand2",
            )
            b.pack(side="left")
            if len(self.tabs) > 1:
                x = tk.Button(
                    f, text="✕", command=lambda i=idx: self.close_tab(i),
                    bg=ACCENT_DIM if active else PANEL_BG, fg=ERROR if active else TEXT_DIM,
                    relief="flat", bd=0, font=(FONT_MONO, 7, "bold"), padx=4, cursor="hand2",
                )
                x.pack(side="left")
        plus = tk.Button(self.tabs_bar, text="+ ABA", command=lambda: self.new_tab("about:home", False))
        plus.pack(side="left", padx=4, ipady=2, ipadx=6)
        style_btn(plus)

    def new_tab(self, url="", load_now=True):
        tab = {"url": url, "title": "Nova Aba", "back": [], "forward": [], "raw": "", "page": None, "tokens": None, "search_results": None, "links": []}
        self.tabs.append(tab)
        self.select_tab(len(self.tabs) - 1)
        if load_now and url:
            self.navigate(url)

    def close_tab(self, idx):
        if len(self.tabs) <= 1:
            return
        del self.tabs[idx]
        self.select_tab(min(idx, len(self.tabs) - 1))

    def select_tab(self, idx):
        self.active_tab_idx = idx
        tab = self.tabs[idx]
        self.url_var.set(tab.get("url") or self.HOME)
        self._render_tabs_bar()
        self._redraw_active_tab()

    def _cur_tab(self):
        return self.tabs[self.active_tab_idx]

    # ── Vista Principal do Navegador (com Links Clicáveis!) ────────────────

    def _build_browser_view(self):
        self.page_title_lbl = tk.Label(self.tab_view, text="Pronto — escreve um termo para pesquisar ou um URL/.onion", bg=BG, fg=ACCENT, font=(FONT_MONO, 10, "bold"), anchor="w")
        self.page_title_lbl.pack(fill="x", padx=8, pady=(4, 2))

        panes = ttk.Panedwindow(self.tab_view, orient="vertical")
        panes.pack(fill="both", expand=True, padx=6, pady=4)

        view_wrap = tk.Frame(panes, bg=PANEL_BG, highlightthickness=1, highlightbackground=ACCENT_DIM)
        self.view_text = scrolledtext.ScrolledText(
            view_wrap, font=(FONT_MONO, 10), bg="#0a121a", fg=TEXT, wrap="word",
            relief="flat", highlightthickness=0, padx=14, pady=10,
        )
        self.view_text.pack(fill="both", expand=True)
        self.view_text.tag_config("title", foreground=ACCENT, font=(FONT_MONO, 12, "bold"))
        self.view_text.tag_config("heading", foreground="#ffb700", font=(FONT_MONO, 10, "bold"))
        self.view_text.tag_config("snippet", foreground=TEXT, font=(FONT_MONO, 9))
        self.view_text.tag_config("url_meta", foreground="#00ff88", font=(FONT_MONO, 8))
        self.view_text.tag_config("dim", foreground=TEXT_DIM, font=(FONT_MONO, 8))
        self.view_text.tag_config("err", foreground=ERROR, font=(FONT_MONO, 10, "bold"))
        self.view_text.configure(state="disabled")
        panes.add(view_wrap, weight=4)

        links_wrap = tk.Frame(panes, bg=PANEL_BG, highlightthickness=1, highlightbackground=ACCENT_DIM)
        tk.Label(links_wrap, text="LIGAÇÕES EXTRAÍDAS DA PÁGINA (duplo clique abre)", bg=PANEL_BG, fg=TEXT_DIM, font=(FONT_MONO, 7, "bold")).pack(anchor="w", padx=8, pady=2)
        self.links_lb = tk.Listbox(links_wrap, height=5, bg="#0a121a", fg=ACCENT, font=(FONT_MONO, 8), relief="flat", selectbackground=ACCENT_DIM)
        self.links_lb.pack(fill="both", expand=True, padx=8, pady=(0, 6))
        self.links_lb.bind("<Double-Button-1>", lambda _e: self._open_extracted_link())
        panes.add(links_wrap, weight=1)

    def _insert_clickable_link(self, label: str, target_url: str, font_tuple=(FONT_MONO, 10, "bold underline"), color=ACCENT):
        self._link_counter += 1
        tag = f"lnk_{self._link_counter}"
        self.view_text.tag_config(tag, foreground=color, font=font_tuple)
        self.view_text.tag_bind(tag, "<Enter>", lambda _e: self.view_text.configure(cursor="hand2"))
        self.view_text.tag_bind(tag, "<Leave>", lambda _e: self.view_text.configure(cursor=""))
        self.view_text.tag_bind(tag, "<Button-1>", lambda _e, u=target_url: self.navigate(u))
        self.view_text.insert("end", label, (tag,))

    def _redraw_active_tab(self):
        tab = self._cur_tab()
        self.page_title_lbl.configure(text=tab.get("title") or "Nova Aba")
        self.view_text.configure(state="normal")
        self.view_text.delete("1.0", "end")
        self.links_lb.delete(0, "end")

        if tab.get("search_results") is not None:
            meta = tab.get("search_meta", {})
            results = tab["search_results"]
            self.view_text.insert("end", f"🔍 RESULTADOS DA PESQUISA ({meta.get('engine','')}) — {len(results)} encontrados\n", ("title",))
            self.view_text.insert("end", f"Termo: {meta.get('query','')}  |  Clique em qualquer resultado azul para abrir:\n" + "─" * 74 + "\n\n", ("dim",))
            if not results:
                self.view_text.insert("end", "Nenhum resultado obtido. Verifica a ligação ou ativa o Tor para pesquisas .onion.\n", ("err",))
            for i, r in enumerate(results, 1):
                self.view_text.insert("end", f"{i}. ", ("dim",))
                self._insert_clickable_link(r["title"] or r["url"], r["url"])
                self.view_text.insert("end", f"\n   {r['url']}\n", ("url_meta",))
                if r.get("snippet"):
                    self.view_text.insert("end", f"   {r['snippet']}\n", ("snippet",))
                self.view_text.insert("end", "\n")
                self.links_lb.insert("end", f"{r['title'][:50]} → {r['url']}")
        elif tab.get("tokens") is not None:
            page = tab.get("page")
            if page:
                self.view_text.insert("end", f"{page.url}\n{page.summary()}\n" + "─" * 74 + "\n\n", ("dim",))
            for kind, txt, href in tab["tokens"][:3500]:
                if kind == "nl":
                    self.view_text.insert("end", "\n")
                elif kind == "heading":
                    self.view_text.insert("end", txt, ("heading",))
                elif kind == "link":
                    absu = urllib.parse.urljoin(tab["url"], href)
                    if absu.startswith(("http://", "https://")):
                        self._insert_clickable_link(txt, absu, (FONT_MONO, 9, "underline"), "#4da6ff")
                    else:
                        self.view_text.insert("end", txt, ("snippet",))
                else:
                    self.view_text.insert("end", txt, ("snippet",))
            for lbl, href in tab.get("links", [])[:250]:
                self.links_lb.insert("end", f"{lbl[:55]} → {href}")
        else:
            self.view_text.insert("end", tab.get("raw") or "Escreve uma pesquisa (ex: 'osint framework') ou um URL / endereço .onion na barra acima e prime Enter.\n", ("snippet",))

        self.view_text.configure(state="disabled")

    def _open_extracted_link(self):
        sel = self.links_lb.curselection()
        if not sel:
            return
        line = self.links_lb.get(sel[0])
        if " → " in line:
            self.navigate(line.split(" → ", 1)[1])

    # ── Navegação & Pesquisa ───────────────────────────────────────────────

    def _classify_input(self, raw: str):
        text = (raw or "").strip()
        if not text:
            raise FetchError("endereço ou pesquisa vazia")
        low = text.lower()
        if low.startswith(("javascript:", "data:", "file:")):
            raise FetchError("esquema bloqueado por segurança")

        scope = self.search_scope_var.get()
        if "Onion" in scope and "://" not in text and not onion_host(text):
            return "search_onion", text
        if "Web" in scope and "://" not in text and not onion_host(text):
            return "search_web", text

        if "://" in text:
            return "url", text
        if onion_host(text):
            ok, reason = onion_v3_check(text)
            if not ok:
                raise FetchError(f"endereço .onion inválido: {reason}")
            return "url", "http://" + text
        if " " in text or "." not in text:
            return "search_web", text
        return "url", "https://" + text

    def navigate(self, url=None, add_history=True):
        if self._busy:
            self.cancel_load()
        raw = url if url is not None else self.url_var.get()
        try:
            mode, target = self._classify_input(raw)
        except FetchError as exc:
            self.status_var.set(str(exc))
            messagebox.showwarning("Navegador", str(exc), parent=self)
            return

        tab = self._cur_tab()
        if add_history and tab.get("url") and tab["url"] != raw:
            tab["back"].append(tab["url"])
            tab["forward"].clear()

        self.main_nb.select(self.tab_view)
        self.url_var.set(target)

        # Auto-ativar Tor para .onion ou pesquisa onion
        need_tor = self.tor_enabled.get() or (mode == "url" and bool(onion_host(target))) or (mode == "search_onion")
        if need_tor and not self.tor_enabled.get():
            self.tor_enabled.set(True)
            self._on_tor_toggle()

        self._cancel = threading.Event()
        self._busy = True
        self.status_var.set(f"a processar: {target}...")
        self.page_title_lbl.configure(text="A carregar...")

        threading.Thread(
            target=self._nav_worker,
            args=(self.active_tab_idx, mode, target, need_tor, self._cancel),
            daemon=True,
        ).start()

    def _nav_worker(self, tab_idx, mode, target, use_tor, cancel_event):
        proxy = ("127.0.0.1", int(self.socks_port_var.get() or 9050), "", "")
        ua = self.ua_var.get()

        # Se precisa de Tor e está parado, tenta arrancar automaticamente se instalado
        if use_tor and not self.tor.is_running():
            if self.tor.is_installed():
                self.after(0, lambda: self.status_var.set("A arrancar Tor embutido automaticamente..."))
                ok, msg = self.tor.start(socks_port=proxy[1])
                self.after(0, self.refresh_tor_state)
                if not ok:
                    self.after(0, lambda: self._on_error(tab_idx, target, f"Tor falhou ao arrancar: {msg}"))
                    return
                proxy = ("127.0.0.1", self.tor.socks_port, "", "")
            else:
                if mode == "url" and onion_host(target):
                    self.after(0, lambda: self._on_error(tab_idx, target, "Tor não instalado/ativo. Vai à aba 'TOR EMBUTIDO' e clica 'BAIXAR TOR BUNDLE' + 'INICIAR TOR'."))
                    return
                use_tor = False

        try:
            if mode == "search_web":
                eng, s_url, results, via_tor = run_web_search(target, use_tor, proxy, ua, cancel_event)
                self.after(0, lambda: self._on_search_ok(tab_idx, eng, target, s_url, results, via_tor))
            elif mode == "search_onion":
                eng, s_url, results, via_tor = run_onion_search(target, use_tor, proxy, ua, cancel_event)
                self.after(0, lambda: self._on_search_ok(tab_idx, eng, target, s_url, results, via_tor))
            else:
                page = http_fetch(target, use_tor=use_tor, proxy=proxy, timeout=NAV_TIMEOUT, user_agent=ua, cancel_event=cancel_event)
                self.after(0, lambda: self._on_page_ok(tab_idx, page))
        except FetchCancelled:
            self.after(0, lambda: self._on_error(tab_idx, target, "Carregamento cancelado."))
        except Exception as exc:
            self.after(0, lambda: self._on_error(tab_idx, target, str(exc)))

    def _on_search_ok(self, tab_idx, engine, query, s_url, results, via_tor):
        self._busy = False
        if tab_idx >= len(self.tabs):
            return
        tab = self.tabs[tab_idx]
        tab["url"] = query
        tab["title"] = f"🔍 {query[:24]}"
        tab["search_results"] = results
        tab["search_meta"] = {"engine": engine, "query": query, "url": s_url}
        tab["tokens"] = None
        tab["page"] = None
        self.status_var.set(f"{engine}: {len(results)} resultados ({'via Tor 🧅' if via_tor else 'direto 🌐'})")
        if tab_idx == self.active_tab_idx:
            self._render_tabs_bar()
            self._redraw_active_tab()

    def _on_page_ok(self, tab_idx, page: FetchedPage):
        self._busy = False
        if tab_idx >= len(self.tabs):
            return
        tab = self.tabs[tab_idx]
        raw = page.text()
        ct = page.header("content-type", "")
        tab["url"] = page.url
        tab["page"] = page
        tab["raw"] = raw
        tab["search_results"] = None

        if "html" in ct or "xml" in ct or "<html" in raw[:400].lower():
            title, tokens, links = parse_html_rich(raw)
            tab["title"] = title or page.url
            tab["tokens"] = tokens
            tab["links"] = [
                (lbl, urllib.parse.urljoin(page.url, href))
                for lbl, href in links
                if urllib.parse.urljoin(page.url, href).startswith(("http://", "https://"))
            ]
        else:
            tab["title"] = page.url
            tab["tokens"] = [("text", raw[:NAV_VIEW_LIMIT], "")]
            tab["links"] = []

        self.status_var.set(page.summary())
        if tab_idx == self.active_tab_idx:
            self.url_var.set(page.url)
            self._render_tabs_bar()
            self._redraw_active_tab()

    def _on_error(self, tab_idx, target, msg):
        self._busy = False
        if tab_idx >= len(self.tabs):
            return
        tab = self.tabs[tab_idx]
        tab["title"] = "Erro"
        tab["search_results"] = None
        tab["tokens"] = None
        tab["raw"] = f"[ERRO AO CARREGAR]\nAlvo: {target}\n\n{msg}"
        self.status_var.set(msg[:120])
        if tab_idx == self.active_tab_idx:
            self._render_tabs_bar()
            self._redraw_active_tab()

    def cancel_load(self):
        if self._busy:
            self._cancel.set()

    def go_back(self):
        tab = self._cur_tab()
        if tab["back"]:
            tab["forward"].append(tab["url"])
            self.navigate(tab["back"].pop(), add_history=False)

    def go_forward(self):
        tab = self._cur_tab()
        if tab["forward"]:
            tab["back"].append(tab["url"])
            self.navigate(tab["forward"].pop(), add_history=False)

    def reload(self):
        self.navigate(self._cur_tab().get("url") or self.url_var.get(), add_history=False)

    def _inspect_headers(self):
        page = self._cur_tab().get("page")
        if not page:
            messagebox.showinfo("Cabeçalhos HTTP", "Carrega primeiro uma página web.", parent=self)
            return
        low = {k.lower(): ", ".join(v) for k, v in page.headers.items()}
        sec = ["strict-transport-security", "content-security-policy", "x-frame-options", "x-content-type-options", "referrer-policy"]
        score = sum(20 for k in sec if k in low)
        lines = [f"URL: {page.url}", f"Nota Segurança: {score}/100", ""]
        lines += [f"{'✓' if k in low else '✗'} {k}: {low.get(k, 'AUSENTE')}" for k in sec]
        lines += ["", "--- Todos os Cabeçalhos ---"] + [f"{k}: {v}" for k, v in low.items()]
        messagebox.showinfo("Cabeçalhos HTTP", "\n".join(lines)[:2500], parent=self)

    # ── Aba Onion & Diretório ──────────────────────────────────────────────

    def _build_onion_tab(self):
        top = tk.Frame(self.tab_onion, bg=BG)
        top.pack(fill="x", padx=10, pady=8)
        tk.Label(top, text="PESQUISA ONION (AHMIA / TORCH) & DIRETÓRIO V3", bg=BG, fg="#ff5c8a", font=(FONT_MONO, 11, "bold")).pack(anchor="w")

        row = tk.Frame(self.tab_onion, bg=BG)
        row.pack(fill="x", padx=10, pady=4)
        self.onion_q_var = tk.StringVar(value="osint")
        e = tk.Entry(row, textvariable=self.onion_q_var, bg=PANEL_BG, fg=TEXT, font=(FONT_MONO, 10), relief="flat", highlightthickness=1, highlightbackground=ACCENT_DIM)
        e.pack(side="left", fill="x", expand=True, padx=(0, 6), ipady=4)
        e.bind("<Return>", lambda _e: self._search_onion_quick())
        b = tk.Button(row, text="🧅 PESQUISAR NA REDE ONION", command=self._search_onion_quick)
        b.pack(side="left", ipady=4, ipadx=10)
        style_btn(b)

        tk.Label(self.tab_onion, text="DIRETÓRIO VERIFICADO (duplo clique abre na aba do navegador):", bg=BG, fg=TEXT_DIM, font=(FONT_MONO, 8)).pack(anchor="w", padx=10, pady=(8, 2))
        self.dir_lb = tk.Listbox(self.tab_onion, bg=PANEL_BG, fg=TEXT, font=(FONT_MONO, 9), relief="flat", selectbackground="#3a1020")
        self.dir_lb.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        for lbl, u in ONION_DIRECTORY:
            self.dir_lb.insert("end", f"{lbl}  ·  {u}")
        self.dir_lb.bind("<Double-Button-1>", lambda _e: self.navigate(ONION_DIRECTORY[self.dir_lb.curselection()[0]][1]) if self.dir_lb.curselection() else None)

    def _search_onion_quick(self):
        q = self.onion_q_var.get().strip()
        if q:
            self.search_scope_var.set("Pesquisa Onion (Ahmia)")
            self.navigate(q)

    # ── Aba Tor Embutido & Teste de Fuga IP ─────────────────────────────────

    def _build_tor_tab(self):
        box = tk.Frame(self.tab_tor, bg=PANEL_BG, highlightthickness=1, highlightbackground=ACCENT_DIM)
        box.pack(fill="x", padx=10, pady=8, ipady=8)
        self.tor_detail_lbl = tk.Label(box, text="A verificar...", bg=PANEL_BG, fg=TEXT, font=(FONT_MONO, 9, "bold"), anchor="w")
        self.tor_detail_lbl.pack(fill="x", padx=10, pady=(4, 6))

        btns = tk.Frame(box, bg=PANEL_BG)
        btns.pack(fill="x", padx=10)
        for txt, cmd in [
            ("▶ INICIAR TOR", self.start_tor),
            ("⏹ PARAR TOR", self.stop_tor),
            ("🔄 NOVA IDENTIDADE", self.new_identity),
            ("📥 BAIXAR TOR BUNDLE", self.download_bundle),
            ("🛡 TESTAR IP / FUGA", self.check_ip_leak),
        ]:
            b = tk.Button(btns, text=txt, command=cmd)
            b.pack(side="left", fill="x", expand=True, padx=3, ipady=5)
            style_btn(b)

        self.tor_log_box = scrolledtext.ScrolledText(self.tab_tor, bg="#0a121a", fg="#aaffaa", font=(FONT_MONO, 8), relief="flat")
        self.tor_log_box.pack(fill="both", expand=True, padx=10, pady=(4, 10))

    def _on_tor_toggle(self):
        self.tor_state_var.set("Tor: ligado (SOCKS5 ativo)" if self.tor_enabled.get() else "Tor: desligado (direto)")

    def refresh_tor_state(self):
        self.tor.find_binary()
        inst = self.tor.is_installed()
        run = self.tor.is_running()
        self.socks_port_var.set(str(self.tor.socks_port))
        self.tor_state_var.set(f"Tor: {'ATIVO :' + str(self.tor.socks_port) if run else ('pronto (parado)' if inst else 'não instalado')}")
        if hasattr(self, "tor_detail_lbl"):
            self.tor_detail_lbl.configure(
                text=f"Binário: {self.tor.tor_binary or 'não encontrado'}  |  Estado: {'A OUVIR' if run else 'parado'}",
                fg="#00ff88" if run else "#ffb700",
            )
            self.tor_log_box.delete("1.0", "end")
            self.tor_log_box.insert("1.0", self.tor.log_tail(80))

    def start_tor(self):
        self.status_var.set("A arrancar Tor...")
        def work():
            ok, msg = self.tor.start(int(self.socks_port_var.get() or 9050), progress=lambda p: self.after(0, lambda: self.status_var.set(f"Tor bootstrap {p}%") if p is not None else None))
            def done():
                self.refresh_tor_state()
                if ok:
                    self.tor_enabled.set(True)
                    self._on_tor_toggle()
                    self.status_var.set(msg)
                else:
                    messagebox.showerror("Tor", msg, parent=self)
            self.after(0, done)
        threading.Thread(target=work, daemon=True).start()

    def stop_tor(self):
        self.tor.stop()
        self.tor_enabled.set(False)
        self.refresh_tor_state()

    def new_identity(self):
        try:
            _ok, msg = self.tor.new_identity()
            self.status_var.set(msg)
        except Exception as exc:
            messagebox.showwarning("Tor ControlPort", str(exc), parent=self)

    def download_bundle(self):
        def work():
            ok, msg = self.tor.download_bundle(progress=lambda m: self.after(0, lambda: self.status_var.set(m)))
            self.after(0, lambda: (self.refresh_tor_state(), messagebox.showinfo("Tor Bundle", msg, parent=self) if ok else messagebox.showerror("Tor Bundle", msg, parent=self)))
        threading.Thread(target=work, daemon=True).start()

    def check_ip_leak(self):
        def work():
            direct, tor_ip, is_tor = "?", "?", "?"
            try:
                p1 = http_fetch("https://api.ipify.org?format=json", use_tor=False, timeout=8)
                direct = json.loads(p1.text()).get("ip", "?")
            except Exception as e:
                direct = f"erro ({e})"
            try:
                proxy = ("127.0.0.1", int(self.socks_port_var.get() or 9050), "", "")
                p2 = http_fetch("https://check.torproject.org/api/ip", use_tor=True, proxy=proxy, timeout=20)
                d = json.loads(p2.text())
                tor_ip, is_tor = d.get("IP", "?"), d.get("IsTor", "?")
            except Exception as e:
                tor_ip = f"erro ({e})"
            self.after(0, lambda: messagebox.showinfo("Teste de Fuga IP", f"IP Direto: {direct}\nIP via Tor: {tor_ip}\nisTor: {is_tor}", parent=self))
        threading.Thread(target=work, daemon=True).start()

    # ── Aba Marcadores ─────────────────────────────────────────────────────

    def _build_bookmarks_tab(self):
        self.bm_lb = tk.Listbox(self.tab_bookmarks, bg=PANEL_BG, fg=TEXT, font=(FONT_MONO, 9), relief="flat")
        self.bm_lb.pack(fill="both", expand=True, padx=10, pady=10)
        self.bm_lb.bind("<Double-Button-1>", lambda _e: self.navigate(self.bookmarks[self.bm_lb.curselection()[0]]["url"]) if self.bm_lb.curselection() else None)
        for b in self.bookmarks:
            self.bm_lb.insert("end", f"{b.get('title')}  ·  {b.get('url')}")

    def add_bookmark(self):
        t = self._cur_tab()
        u = t.get("url") or self.url_var.get().strip()
        if not u:
            return
        self.bookmarks.append({"title": (t.get("title") or u)[:60], "url": u})
        self._save_json(self.bookmarks_file, self.bookmarks)
        self.bm_lb.insert("end", f"{self.bookmarks[-1]['title']}  ·  {u}")
        self.status_var.set("Marcador guardado.")


if __name__ == "__main__":
    root = tk.Tk()
    root.title("AmX // Navegador Pro (Clearweb + Onion)")
    root.geometry("1120x740")
    root.configure(bg=BG)
    app = BrowserProWidget(root)
    app.pack(fill="both", expand=True)
    root.mainloop()