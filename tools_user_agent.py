"""tools_user_agent.py — UserAgentRotator: ferramenta AMX.

Gera e gere User-Agents realistas para OSINT / spiders / fuzzing:

  - Lista curated de UAs reais (Chrome, Firefox, Safari, Edge, mobile, bots)
  - Rotação com filtros (SO, browser, mobile-only, desktop-only)
  - Aleatório, sequencial ou com pesos
  - Header set pronto a usar para requests HTTP
  - Estatísticas de uso

Para integrar na app principal, importa a classe:

    from tools_user_agent import UserAgentRotator
    # ou usa apenas a lógica:
    from tools_user_agent import UserAgentPool, build_headers

Standalone (sem GUI):

    >>> pool = UserAgentPool()
    >>> ua = pool.random()
    >>> headers = build_headers(ua)
    >>> headers["User-Agent"]
    'Mozilla/5.0 ...'

Com GUI (quando integrado):

    UserAgentRotator(parent_app)
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional


# ── Base ToolWindow (local) ───────────────────────────────────────────
#
# Quando integrado no Versionv3.py, esta classe pode ser substituída
# pela `ToolWindow` real da app. Mantemos uma versão local para que
# a ferramenta possa correr isolada (testes, scripts).

try:
    import tkinter as tk
    from tkinter import scrolledtext
    _TK_AVAILABLE = True
except ImportError:
    _TK_AVAILABLE = False


if _TK_AVAILABLE:

    class _BaseToolWindow(tk.Toplevel):
        """Espelho mínimo de ToolWindow do Versionv3.py.

        Quando integrado na app, este _BaseToolWindow pode ser escondido
        e o código da ferramenta ajustado para herdar de ToolWindow.
        """

        def __init__(self, parent, title: str, size: str):
            super().__init__(parent)
            self.title(title)
            self.geometry(size)
            self.resizable(False, False)
            # Tema escuro conservador (não dependemos das constantes da app)
            self.configure(bg="#05080d")


# ── Modelo de dados ───────────────────────────────────────────────────


@dataclass(frozen=True)
class UserAgent:
    """User-Agent estruturado."""

    value: str
    browser: str          # Chrome / Firefox / Safari / Edge / Other
    os: str               # Windows / macOS / Linux / Android / iOS
    device: str           # desktop / mobile / bot
    version: str = ""     # ex: "124.0" (vazio = desconhecido)
    notes: str = ""       # ex: "headless", "common"

    def short_label(self) -> str:
        return f"{self.browser} {self.version}".strip() or self.browser


# ── Pool curated de User-Agents ────────────────────────────────────────
#
# Valores realistas capturados em 2026-01. Não são dinâmicos (a app
# funciona offline) mas cobrem os 90% de casos de OSINT.
#
# Para adicionar mais: UserAgentPool().register(UserAgent(...))

DEFAULT_POOL: List[UserAgent] = [
    # ── Desktop / Windows ──────────────────────────────────────────────
    UserAgent(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Chrome", "Windows", "desktop", "124.0", "common",
    ),
    UserAgent(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        "Chrome", "Windows", "desktop", "123.0",
    ),
    UserAgent(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
        "Firefox", "Windows", "desktop", "124.0", "common",
    ),
    UserAgent(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
        "Firefox", "Windows", "desktop", "123.0",
    ),
    UserAgent(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.2478.51",
        "Edge", "Windows", "desktop", "124.0", "common",
    ),

    # ── Desktop / macOS ────────────────────────────────────────────────
    UserAgent(
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
        "Safari", "macOS", "desktop", "17.4", "common",
    ),
    UserAgent(
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Chrome", "macOS", "desktop", "124.0",
    ),
    UserAgent(
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:124.0) Gecko/20100101 Firefox/124.0",
        "Firefox", "macOS", "desktop", "124.0",
    ),

    # ── Desktop / Linux ────────────────────────────────────────────────
    UserAgent(
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Chrome", "Linux", "desktop", "124.0",
    ),
    UserAgent(
        "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:124.0) Gecko/20100101 Firefox/124.0",
        "Firefox", "Linux", "desktop", "124.0", "common",
    ),

    # ── Mobile / Android ───────────────────────────────────────────────
    UserAgent(
        "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.6367.111 Mobile Safari/537.36",
        "Chrome", "Android", "mobile", "124.0", "common",
    ),
    UserAgent(
        "Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Mobile Safari/537.36",
        "Chrome", "Android", "mobile", "123.0",
    ),
    UserAgent(
        "Mozilla/5.0 (Android 14; Mobile; rv:124.0) Gecko/124.0 Firefox/124.0",
        "Firefox", "Android", "mobile", "124.0",
    ),

    # ── Mobile / iOS ───────────────────────────────────────────────────
    UserAgent(
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
        "Safari", "iOS", "mobile", "17.4", "common",
    ),
    UserAgent(
        "Mozilla/5.0 (iPad; CPU OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
        "Safari", "iOS", "mobile", "17.4",
    ),

    # ── Bots de pesquisa (úteis para testes de fingerprinting) ───────
    UserAgent(
        "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
        "Googlebot", "Other", "bot", "2.1", "search-engine",
    ),
    UserAgent(
        "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)",
        "Bingbot", "Other", "bot", "2.0", "search-engine",
    ),

    # ── Ferramentas (curl, wget, python-requests) ─────────────────────
    UserAgent(
        "curl/8.5.0",
        "curl", "Other", "desktop", "8.5.0", "cli",
    ),
    UserAgent(
        "python-requests/2.31.0",
        "python-requests", "Other", "desktop", "2.31.0", "cli",
    ),
]


# ── Pool com filtros ───────────────────────────────────────────────────


@dataclass
class _UsageStat:
    times_seen: int = 0
    last_seen: float = 0.0


class UserAgentPool:
    """Pool de User-Agents com filtros, rotação e estatísticas."""

    def __init__(self, pool: Optional[List[UserAgent]] = None):
        self._pool: List[UserAgent] = list(pool if pool is not None else DEFAULT_POOL)
        self._stats: Dict[str, _UsageStat] = {}
        self._rng = random.Random()

    # ── API principal ──────────────────────────────────────────────────

    def register(self, ua: UserAgent) -> None:
        """Adiciona um novo UA ao pool (sem reinicializar)."""
        if not isinstance(ua, UserAgent):
            raise TypeError("Esperava UserAgent")
        self._pool.append(ua)

    def all(self) -> List[UserAgent]:
        """Devolve uma cópia da lista completa."""
        return list(self._pool)

    def filter(
        self,
        browser: Optional[str] = None,
        os: Optional[str] = None,
        device: Optional[str] = None,
        exclude_browser: Optional[str] = None,
        exclude_device: Optional[str] = None,
    ) -> List[UserAgent]:
        """Devolve UAs que casam com os filtros (todos opcionais)."""
        out = []
        for ua in self._pool:
            if browser is not None and ua.browser != browser:
                continue
            if os is not None and ua.os != os:
                continue
            if device is not None and ua.device != device:
                continue
            if exclude_browser is not None and ua.browser == exclude_browser:
                continue
            if exclude_device is not None and ua.device == exclude_device:
                continue
            out.append(ua)
        return out

    def random(
        self,
        browser: Optional[str] = None,
        os: Optional[str] = None,
        device: Optional[str] = None,
    ) -> UserAgent:
        """Devolve um UA aleatório do pool (ou subconjunto filtrado)."""
        candidates = self.filter(browser=browser, os=os, device=device)
        if not candidates:
            raise ValueError(
                "Nenhum User-Agent corresponde aos filtros. "
                f"browser={browser!r} os={os!r} device={device!r}"
            )
        ua = self._rng.choice(candidates)
        self._record(ua)
        return ua

    def weighted(
        self,
        weights: Dict[str, float],
        browser: Optional[str] = None,
        os: Optional[str] = None,
        device: Optional[str] = None,
    ) -> UserAgent:
        """Rotação ponderada: cada browser recebe um peso (default 1.0)."""
        candidates = self.filter(browser=browser, os=os, device=device)
        if not candidates:
            raise ValueError("Nenhum User-Agent corresponde aos filtros.")
        weights_list = [weights.get(ua.browser, 1.0) for ua in candidates]
        if sum(weights_list) <= 0:
            raise ValueError("Soma de pesos deve ser > 0")
        ua = self._rng.choices(candidates, weights=weights_list, k=1)[0]
        self._record(ua)
        return ua

    def stats(self) -> Dict[str, dict]:
        """Devolve as estatísticas de uso por UA."""
        out: Dict[str, dict] = {}
        for ua in self._pool:
            s = self._stats.get(ua.value, _UsageStat())
            out[ua.value] = {
                "times_seen": s.times_seen,
                "last_seen": s.last_seen,
                "browser": ua.browser,
                "os": ua.os,
                "device": ua.device,
            }
        return out

    def clear_stats(self) -> None:
        self._stats.clear()

    # ── Internos ───────────────────────────────────────────────────────

    def _record(self, ua: UserAgent) -> None:
        s = self._stats.setdefault(ua.value, _UsageStat())
        s.times_seen += 1
        s.last_seen = time.time()


# ── Helpers ────────────────────────────────────────────────────────────


def build_headers(ua: UserAgent, accept_language: str = "en-US,en;q=0.9") -> Dict[str, str]:
    """Constrói um set de headers HTTP prontos a usar."""
    return {
        "User-Agent": ua.value,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": accept_language,
        "Accept-Encoding": "gzip, deflate, br",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }


# ── GUI (quando integrado) ────────────────────────────────────────────

if _TK_AVAILABLE:

    class UserAgentRotator(_BaseToolWindow):
        """Janela para inspeccionar e gerar User-Agents rotativos."""

        def __init__(self, parent):
            super().__init__(parent, "AMX // User-Agent Rotator", "640x520")
            self.pool = UserAgentPool()
            self._build_ui()

        def _build_ui(self):
            from tkinter import ttk
            tk.Label(self, text="USER-AGENT ROTATOR", bg="#05080d", fg="#00e5ff",
                     font=("Consolas", 12, "bold")).pack(pady=8)

            # Filtros
            filt = tk.Frame(self, bg="#05080d")
            filt.pack(fill="x", padx=14, pady=6)
            tk.Label(filt, text="Browser:", bg="#05080d", fg="#8fa3b1",
                     font=("Consolas", 9)).pack(side="left")
            self.browser_var = tk.StringVar(value="(todos)")
            browser_menu = ttk.Combobox(filt, textvariable=self.browser_var,
                                        values=["(todos)", "Chrome", "Firefox",
                                                "Safari", "Edge", "Googlebot",
                                                "Bingbot", "curl"],
                                        width=10, state="readonly")
            browser_menu.pack(side="left", padx=6)

            tk.Label(filt, text="OS:", bg="#05080d", fg="#8fa3b1",
                     font=("Consolas", 9)).pack(side="left")
            self.os_var = tk.StringVar(value="(todos)")
            os_menu = ttk.Combobox(filt, textvariable=self.os_var,
                                   values=["(todos)", "Windows", "macOS", "Linux",
                                           "Android", "iOS"],
                                   width=10, state="readonly")
            os_menu.pack(side="left", padx=6)

            tk.Label(filt, text="Device:", bg="#05080d", fg="#8fa3b1",
                     font=("Consolas", 9)).pack(side="left")
            self.device_var = tk.StringVar(value="(todos)")
            device_menu = ttk.Combobox(filt, textvariable=self.device_var,
                                       values=["(todos)", "desktop", "mobile", "bot"],
                                       width=10, state="readonly")
            device_menu.pack(side="left", padx=6)

            # Botões
            btn_row = tk.Frame(self, bg="#05080d")
            btn_row.pack(fill="x", padx=14, pady=6)
            for txt, cmd in [
                ("🎲 RANDOM", self.action_random),
                ("📋 COPIAR HEADERS", self.action_copy),
                ("📊 ESTATÍSTICAS", self.action_stats),
            ]:
                b = tk.Button(btn_row, text=txt, command=cmd,
                              bg="#0a2e36", fg="#00e5ff", relief="flat",
                              font=("Consolas", 9), activebackground="#00e5ff",
                              activeforeground="#05080d")
                b.pack(side="left", padx=4, fill="x", expand=True, ipady=5)

            # Output
            self.out = scrolledtext.ScrolledText(self, font=("Consolas", 9),
                                                  bg="#0a141d", fg="#d8f8ff",
                                                  relief="flat",
                                                  highlightthickness=1,
                                                  highlightbackground="#0a2e36")
            self.out.pack(fill="both", expand=True, padx=14, pady=10)
            self.out.insert("1.0",
                "User-Agent Rotator pronto.\n\n"
                f"Pool carregado com {len(self.pool.all())} UAs.\n"
                "Escolhe filtros, clica RANDOM para sortear, ou COPIAR HEADERS "
                "para ter o set completo pronto para colar em código.\n")

        def _filters(self):
            b = None if self.browser_var.get() == "(todos)" else self.browser_var.get()
            o = None if self.os_var.get() == "(todos)" else self.os_var.get()
            d = None if self.device_var.get() == "(todos)" else self.device_var.get()
            return b, o, d

        def action_random(self):
            try:
                ua = self.pool.random(*self._filters())
            except ValueError as e:
                self.out.delete("1.0", "end")
                self.out.insert("1.0", f"ERRO: {e}")
                return
            headers = build_headers(ua)
            txt = (
                f"User-Agent sorteado: {ua.short_label()}\n"
                f"  OS: {ua.os} | Device: {ua.device}\n\n"
                f"{ua.value}\n\n"
                "─── HEADERS COMPLETOS ───\n"
                + "\n".join(f"{k}: {v}" for k, v in headers.items())
                + "\n"
            )
            self.out.delete("1.0", "end")
            self.out.insert("1.0", txt)

        def action_copy(self):
            ua = self.pool.random(*self._filters())
            headers = build_headers(ua)
            self.clipboard_clear()
            self.clipboard_append("\n".join(f"{k}: {v}" for k, v in headers.items()))
            self.out.delete("1.0", "end")
            self.out.insert("1.0", f"Headers copiados para clipboard ({len(headers)} linhas).\n")

        def action_stats(self):
            s = self.pool.stats()
            lines = ["─── ESTATÍSTICAS DE USO ───\n"]
            for ua_str, info in sorted(s.items(), key=lambda kv: -kv[1]["times_seen"]):
                if info["times_seen"] > 0:
                    lines.append(f"[{info['times_seen']:>4}x] {ua_str[:80]}")
            self.out.delete("1.0", "end")
            self.out.insert("1.0", "\n".join(lines) + "\n")
