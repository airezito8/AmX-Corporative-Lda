"""tools_dns_lookup.py — DnsLookupTool: DNS-over-HTTPS lookup sem dependências.

Consulta registos DNS via DNS-over-HTTPS (DoH) usando apenas stdlib:

    - Tipos suportados: A, AAAA, MX, NS, TXT, CNAME, SOA
    - Providers: Cloudflare (1.1.1.1) e Google (8.8.8.8)
    - Cache local com TTL (via aircache.DiskCache)
    - JSON puro (sem dnspython, sem requests)

Uso standalone:

    >>> from tools_dns_lookup import lookup
    >>> records = lookup("example.com", record_type="A")
    >>> records[0]["data"]
    '93.184.216.34'

Com GUI (quando integrado):

    DnsLookupTool(parent_app)
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Dict, List

try:
    from airlog import get_logger
    log = get_logger("dns")
except Exception:
    log = None


# ── Configuração ──────────────────────────────────────────────────────


DOH_ENDPOINTS = {
    "cloudflare": "https://1.1.1.1/dns-query",
    "google": "https://dns.google/resolve",
}

RECORD_TYPES = {"A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA"}

DEFAULT_TIMEOUT = 8.0


@dataclass
class DnsRecord:
    name: str
    type: str
    data: str
    ttl: int = 0

    def to_dict(self) -> dict:
        return {"name": self.name, "type": self.type, "data": self.data, "ttl": self.ttl}


# ── Cache opcional ─────────────────────────────────────────────────────

_cache = None


def _get_cache():
    """Lazy-init do cache (só se o módulo aircache estiver disponível)."""
    global _cache
    if _cache is None:
        try:
            from aircache import DiskCache
            _cache = DiskCache()
        except Exception:
            _cache = False  # marca como indisponível
    return _cache or None


# ── Core: chamada DoH ─────────────────────────────────────────────────


def _doh_query(name: str, record_type: str, provider: str, timeout: float) -> dict:
    """Faz uma query DoH e devolve o JSON cru da resposta."""
    if record_type not in RECORD_TYPES:
        raise ValueError(f"Tipo inválido: {record_type}; esperado um de {RECORD_TYPES}")
    if provider not in DOH_ENDPOINTS:
        raise ValueError(f"Provider inválido: {provider}; esperado um de {list(DOH_ENDPOINTS)}")

    # Ambos os providers usam `name` + `type` na query string e devolvem
    # JSON quando o Accept é application/dns-json.
    params = urllib.parse.urlencode({"name": name, "type": record_type})
    full_url = f"{DOH_ENDPOINTS[provider]}?{params}"
    req = urllib.request.Request(
        full_url, headers={"Accept": "application/dns-json"}
    )

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw)


def _normalize_google_response(payload: dict, name: str, record_type: str) -> List[DnsRecord]:
    """Converte resposta Google DoH (formato JSON dns-json) em DnsRecord list."""
    out: List[DnsRecord] = []
    answers = payload.get("Answer", []) or []
    for ans in answers:
        # Google: {"name": "...", "type": 1, "TTL": 300, "data": "1.2.3.4"}
        # type 1=A, 28=AAAA, 5=CNAME, 15=MX, 2=NS, 16=TXT, 6=SOA
        type_map = {1: "A", 28: "AAAA", 5: "CNAME", 15: "MX", 2: "NS",
                    16: "TXT", 6: "SOA", 12: "PTR"}
        try:
            t = type_map.get(int(ans.get("type", 0)), str(ans.get("type", "")))
        except (TypeError, ValueError):
            t = ""
        if t and t != record_type:
            # Só interessa o tipo pedido (ignora CNAMEs da cadeia, etc.)
            continue
        try:
            ttl = int(ans.get("TTL") or 0)
        except (TypeError, ValueError):
            ttl = 0
        out.append(DnsRecord(
            name=str(ans.get("name") or name).rstrip("."),
            type=t or record_type,
            data=str(ans.get("data") or ""),
            ttl=ttl,
        ))
    return out


def _normalize_cloudflare_response(payload: dict, name: str, record_type: str) -> List[DnsRecord]:
    """Cloudflare DoH: {"Status": 0, "Answer": [{"name":..,"type":1,"TTL":..,"data":..}, ...]}"""
    return _normalize_google_response(payload, name, record_type)


def lookup(
    name: str,
    record_type: str = "A",
    provider: str = "cloudflare",
    timeout: float = DEFAULT_TIMEOUT,
    use_cache: bool = True,
    cache_ttl: int = 3600,
) -> List[Dict]:
    """Lookup DNS over HTTPS.

    Args:
        name: domínio a consultar (ex: "example.com").
        record_type: A, AAAA, MX, NS, TXT, CNAME, SOA.
        provider: "cloudflare" (default) ou "google".
        timeout: timeout HTTP em segundos.
        use_cache: se True, usa cache local com TTL cache_ttl.
        cache_ttl: tempo de cache em segundos.

    Returns:
        Lista de dicts com {name, type, data, ttl}. Vazia se sem resultados.
    """
    name = name.strip().lower().rstrip(".")
    if not name:
        raise ValueError("name vazio")
    if record_type not in RECORD_TYPES:
        raise ValueError(f"Tipo inválido: {record_type}")
    if provider not in DOH_ENDPOINTS:
        raise ValueError(
            f"Provider inválido: {provider}; esperado um de {list(DOH_ENDPOINTS)}"
        )

    # ── Cache ────────────────────────────────────────────────────────
    cache_key = f"dns:{provider}:{record_type}"
    cache_params = {"name": name}
    cache = _get_cache() if use_cache else None
    if cache is not None:
        cached = cache.get(cache_key, params=cache_params)
        if cached is not None:
            if log:
                log.debug("dns cache hit %s %s", record_type, name)
            return cached

    # ── Rede ─────────────────────────────────────────────────────────
    payload = _doh_query(name, record_type, provider, timeout)
    if provider == "cloudflare":
        records = _normalize_cloudflare_response(payload, name, record_type)
    else:
        records = _normalize_google_response(payload, name, record_type)

    result = [r.to_dict() for r in records]

    # ── Cache write ──────────────────────────────────────────────────
    if cache is not None and payload.get("Status", -1) == 0:
        cache.set(cache_key, result, params=cache_params, ttl_seconds=cache_ttl)

    if log:
        log.info("dns lookup %s %s via %s: %d records",
                 record_type, name, provider, len(result))
    return result


# ── Wrappers convenientes ──────────────────────────────────────────────


def lookup_a(name: str, **kwargs) -> List[Dict]:
    return lookup(name, "A", **kwargs)


def lookup_mx(name: str, **kwargs) -> List[Dict]:
    return lookup(name, "MX", **kwargs)


def lookup_txt(name: str, **kwargs) -> List[Dict]:
    return lookup(name, "TXT", **kwargs)


def lookup_ns(name: str, **kwargs) -> List[Dict]:
    return lookup(name, "NS", **kwargs)


# ── GUI ────────────────────────────────────────────────────────────────

try:
    import tkinter as tk
    from tkinter import ttk, scrolledtext, messagebox
    _TK_AVAILABLE = True
except ImportError:
    _TK_AVAILABLE = False


if _TK_AVAILABLE:

    class DnsLookupTool:
        """Janela para lookups DNS-over-HTTPS."""

        def __init__(self, parent):
            self.win = tk.Toplevel(parent)
            self.win.title("AMX // DNS Lookup (DoH)")
            self.win.geometry("720x600")
            self.win.configure(bg="#05080d")

            tk.Label(self.win, text="🌐 DNS LOOKUP — DNS-OVER-HTTPS",
                     bg="#05080d", fg="#00e5ff",
                     font=("Consolas", 12, "bold")).pack(pady=8)

            # Linha de input
            row = tk.Frame(self.win, bg="#05080d")
            row.pack(fill="x", padx=14, pady=6)
            tk.Label(row, text="Domínio:", bg="#05080d", fg="#8fa3b1",
                     font=("Consolas", 9)).pack(side="left")
            self.domain_var = tk.StringVar()
            self.domain_entry = tk.Entry(row, textvariable=self.domain_var,
                                          bg="#0a141d", fg="#d8f8ff",
                                          font=("Consolas", 11), relief="flat",
                                          highlightthickness=1,
                                          highlightbackground="#0a2e36",
                                          insertbackground="#00e5ff")
            self.domain_entry.pack(side="left", fill="x", expand=True, padx=8, ipady=5)
            self.domain_entry.insert(0, "example.com")
            self.domain_entry.bind("<Return>", lambda e: self.action_lookup())

            # Provider / tipo
            opt_row = tk.Frame(self.win, bg="#05080d")
            opt_row.pack(fill="x", padx=14, pady=6)
            tk.Label(opt_row, text="Provider:", bg="#05080d", fg="#8fa3b1",
                     font=("Consolas", 9)).pack(side="left")
            self.provider_var = tk.StringVar(value="cloudflare")
            ttk.Combobox(opt_row, textvariable=self.provider_var,
                         values=list(DOH_ENDPOINTS), width=12,
                         state="readonly").pack(side="left", padx=6)

            tk.Label(opt_row, text="Tipo:", bg="#05080d", fg="#8fa3b1",
                     font=("Consolas", 9)).pack(side="left")
            self.type_var = tk.StringVar(value="A")
            ttk.Combobox(opt_row, textvariable=self.type_var,
                         values=sorted(RECORD_TYPES), width=8,
                         state="readonly").pack(side="left", padx=6)

            # Botões
            btn_row = tk.Frame(self.win, bg="#05080d")
            btn_row.pack(fill="x", padx=14, pady=6)
            for txt, cmd in [
                ("🔍 LOOKUP", self.action_lookup),
                ("📋 TODOS OS TIPOS", self.action_all_types),
                ("🗑 LIMPAR CACHE", self.action_clear_cache),
            ]:
                b = tk.Button(btn_row, text=txt, command=cmd,
                              bg="#0a2e36", fg="#00e5ff", relief="flat",
                              font=("Consolas", 9), activebackground="#00e5ff",
                              activeforeground="#05080d")
                b.pack(side="left", padx=4, fill="x", expand=True, ipady=5)

            # Output
            self.out = scrolledtext.ScrolledText(self.win, font=("Consolas", 9),
                                                  bg="#0a141d", fg="#d8f8ff",
                                                  relief="flat",
                                                  highlightthickness=1,
                                                  highlightbackground="#0a2e36")
            self.out.pack(fill="both", expand=True, padx=14, pady=10)
            self.out.insert("1.0",
                "DNS Lookup via DNS-over-HTTPS (DoH).\n\n"
                "Privado: as queries vão encriptadas para Cloudflare/Google.\n"
                "Cache local activado por defeito (TTL 1h).\n"
                "Pressiona ENTER ou clica LOOKUP para começar.\n")

        def action_lookup(self):
            domain = self.domain_var.get().strip()
            if not domain:
                messagebox.showwarning("Aviso", "Indica um domínio.")
                return
            try:
                results = lookup(
                    domain,
                    record_type=self.type_var.get(),
                    provider=self.provider_var.get(),
                )
            except Exception as e:
                self.out.delete("1.0", "end")
                self.out.insert("1.0", f"ERRO: {e}\n")
                return

            if not results:
                txt = f"Sem registos {self.type_var.get()} para {domain}.\n"
            else:
                txt = f"─── {len(results)} registo(s) {self.type_var.get()} para {domain} ───\n\n"
                for r in results:
                    txt += f"  {r['type']:6s}  TTL={r['ttl']:<5d}  {r['data']}\n"
            self.out.delete("1.0", "end")
            self.out.insert("1.0", txt)

        def action_all_types(self):
            domain = self.domain_var.get().strip()
            if not domain:
                messagebox.showwarning("Aviso", "Indica um domínio.")
                return
            txt = f"─── LOOKUP COMPLETO: {domain} ───\n\n"
            for rt in ["A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA"]:
                try:
                    results = lookup(
                        domain, record_type=rt,
                        provider=self.provider_var.get(),
                    )
                    txt += f"[{rt}] {len(results)} resultado(s)\n"
                    for r in results[:5]:
                        txt += f"   {r['data']}\n"
                    if len(results) > 5:
                        txt += f"   ... +{len(results) - 5} mais\n"
                except Exception as e:
                    txt += f"[{rt}] ERRO: {e}\n"
                txt += "\n"
            self.out.delete("1.0", "end")
            self.out.insert("1.0", txt)

        def action_clear_cache(self):
            cache = _get_cache()
            if cache is None:
                messagebox.showinfo("Cache", "Cache indisponível.")
                return
            removed = cache.clear()
            messagebox.showinfo("Cache", f"Removidas {removed} entradas do cache DNS.")


def _standalone_main():
    """Para testar manualmente: python tools_dns_lookup.py example.com A"""
    import sys
    if len(sys.argv) < 2:
        print("Uso: python tools_dns_lookup.py <domínio> [A|AAAA|MX|NS|TXT|...]")
        return
    domain = sys.argv[1]
    rt = sys.argv[2] if len(sys.argv) > 2 else "A"
    try:
        results = lookup(domain, rt)
        for r in results:
            print(f"  {r['type']:6s}  TTL={r['ttl']:<5d}  {r['data']}")
        if not results:
            print("  (sem resultados)")
    except Exception as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(_standalone_main())
