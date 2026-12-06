#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
amx_sentinela.py — Sentinela de Segurança Local e LAN (baseado e melhorado sobre VigilanciaPC)
Modo report-only:
- Teste de ligação e IP/sub-rede local
- Scan Rápido (LAN /24 + portas conhecidas + banners + Reverse DNS)
- Scan Completo (--hard): 65.535 portas TCP em 127.0.0.1 + LAN + HTTP admin paths (HEAD) + avisos de risco
- Vigilância Contínua (Watch) com baseline/diff (só alerta quando algo muda)
- Saída configurável: Discord Webhook e/ou Relatórios Markdown locais no PC
"""

import concurrent.futures
import datetime
import ipaddress
import json
import os
import platform
import re
import shutil
import socket
import ssl
import sys
import threading
import time
import urllib.error
import urllib.request
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SENTINELA_CFG_FILE = os.path.join(BASE_DIR, "sentinela_config.json")
SENTINELA_STATE_FILE = os.path.join(BASE_DIR, "sentinela_estado.json")
SENTINELA_DEFAULT_OUT = os.path.join(BASE_DIR, "sentinela_reports")

BG = "#05080d"
PANEL_BG = "#0b0f16"
ACCENT = "#00e5ff"
ACCENT_DIM = "#0a2e36"
TEXT = "#d8f8ff"
TEXT_DIM = "#5e7a85"
ERROR = "#ff3b5c"
BTN_BG = "#0e1620"
FONT_MONO = "Consolas"

COMMON_PORTS = [21, 22, 23, 25, 53, 80, 135, 139, 443, 445, 554, 1883, 3306, 3389, 5000, 5432, 5900, 8000, 8080, 8443]

PORT_RISKS = {
    21: "FTP em texto claro",
    23: "Telnet sem cifragem (desativar recomendado)",
    139: "NetBIOS exposto",
    445: "SMB exposto — risco elevado em redes partilhadas",
    3306: "MySQL exposto na interface",
    3389: "RDP exposto — restringir à LAN/VPN",
    5432: "PostgreSQL exposto",
    5900: "VNC exposto",
}

HTTP_ADMIN_PATHS = ["/admin", "/login", "/dashboard", "/phpmyadmin"]


def style_btn(btn):
    btn.configure(
        bg=BTN_BG, fg=ACCENT, activebackground=ACCENT_DIM, activeforeground=ACCENT,
        relief="flat", bd=0, font=(FONT_MONO, 8, "bold"), cursor="hand2",
        highlightthickness=1, highlightbackground=ACCENT_DIM,
    )


def default_sentinela_config() -> dict:
    return {
        "webhook_enabled": True,
        "webhook_url": "https://discord.com/api/webhooks/1579251913843810394/2LQhviP2YMNa31wNjeznJESLot-CGb3FMkBvsXKVg1FULjJHqqxff1Los1Eo0N4dxyBb",
        "save_local": True,
        "output_dir": SENTINELA_DEFAULT_OUT,
        "only_changes": True,
        "watch_interval_sec": 300,
        "check_http_paths": True,
        "check_js_secrets": True,
    }


def load_sentinela_config(path: str = SENTINELA_CFG_FILE) -> dict:
    cfg = default_sentinela_config()
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                cfg.update(raw)
        except Exception:
            pass
    return cfg


def save_sentinela_config(cfg: dict, path: str = SENTINELA_CFG_FILE):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


class SentinelaEngine:
    """Motor de inspeção passiva/report-only da máquina local e rede LAN."""

    def __init__(self, stop_event: threading.Event = None):
        self.stop_event = stop_event or threading.Event()

    @staticmethod
    def get_local_ip() -> str:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.6)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"

    @staticmethod
    def test_connectivity() -> dict:
        local_ip = SentinelaEngine.get_local_ip()
        inet_ok = False
        try:
            with socket.create_connection(("1.1.1.1", 443), timeout=2.0):
                inet_ok = True
        except OSError:
            pass
        return {
            "hostname": socket.gethostname(),
            "os": f"{platform.system()} {platform.release()}",
            "local_ip": local_ip,
            "subnet": str(ipaddress.IPv4Network(f"{local_ip}/24", strict=False)),
            "internet": inet_ok,
        }

    @staticmethod
    def _grab_banner(ip: str, port: int, timeout: float = 0.8) -> str:
        try:
            if port in (80, 8000, 8080):
                with socket.create_connection((ip, port), timeout=timeout) as s:
                    s.sendall(f"HEAD / HTTP/1.0\r\nHost: {ip}\r\n\r\n".encode("ascii"))
                    raw = s.recv(1024).decode("utf-8", errors="replace")
                for ln in raw.splitlines():
                    if ln.lower().startswith("server:"):
                        return ln.strip()
                return raw.splitlines()[0].strip() if raw.splitlines() else "HTTP"
            if port in (443, 8443):
                ctx = ssl._create_unverified_context()
                with socket.create_connection((ip, port), timeout=timeout) as raw_s:
                    with ctx.wrap_socket(raw_s, server_hostname=ip) as tls:
                        tls.sendall(f"HEAD / HTTP/1.0\r\nHost: {ip}\r\n\r\n".encode("ascii"))
                        raw = tls.recv(1024).decode("utf-8", errors="replace")
                for ln in raw.splitlines():
                    if ln.lower().startswith("server:"):
                        return "TLS " + ln.strip()
                return "HTTPS/TLS"
            with socket.create_connection((ip, port), timeout=timeout) as s:
                if port in (21, 22, 25):
                    return s.recv(256).decode("utf-8", errors="replace").strip()[:80]
        except Exception:
            pass
        return ""

    @staticmethod
    def _check_http_admin_and_js(ip: str, port: int, check_js: bool = True) -> list:
        notes = []
        scheme = "https" if port in (443, 8443) else "http"
        base = f"{scheme}://{ip}:{port}"
        ctx = ssl._create_unverified_context() if scheme == "https" else None

        for p in HTTP_ADMIN_PATHS:
            try:
                req = urllib.request.Request(base + p, method="HEAD", headers={"User-Agent": "AMX-Sentinela/1.0"})
                with urllib.request.urlopen(req, timeout=1.5, context=ctx) as r:
                    if r.status in (200, 401, 403):
                        notes.append(f"HTTP path {p} -> {r.status}")
            except urllib.error.HTTPError as e:
                if e.code in (401, 403):
                    notes.append(f"HTTP path {p} -> {e.code}")
            except Exception:
                pass

        if check_js:
            try:
                req = urllib.request.Request(base + "/", headers={"User-Agent": "AMX-Sentinela/1.0"})
                with urllib.request.urlopen(req, timeout=2.0, context=ctx) as r:
                    html_txt = r.read(131072).decode("utf-8", errors="replace")
                if re.search(r"(?:api[_-]?key|secret|bearer)\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}['\"]", html_txt, re.I):
                    notes.append("⚠ Possível token/chave literal exposto no HTML/JS inicial")
            except Exception:
                pass
        return notes

    def _scan_host_ports(self, ip: str, ports: list, timeout: float = 0.25, workers: int = 40) -> list:
        open_ports = []
        lock = threading.Lock()

        def probe(p):
            if self.stop_event.is_set():
                return
            try:
                with socket.create_connection((ip, p), timeout=timeout):
                    with lock:
                        open_ports.append(p)
            except OSError:
                pass

        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            ex.map(probe, ports)
        return sorted(open_ports)

    def scan(self, hard: bool = False, cfg: dict = None, on_progress=None) -> dict:
        cfg = cfg or load_sentinela_config()
        info = self.test_connectivity()
        local_ip = info["local_ip"]
        prefix = ".".join(local_ip.split(".")[:3]) + "."

        # 1) Localhost (127.0.0.1)
        if on_progress:
            on_progress("A analisar 127.0.0.1 (todas as 65535 portas)..." if hard else "A analisar 127.0.0.1 (portas conhecidas)...")
        pc_ports_list = list(range(1, 65536)) if hard else COMMON_PORTS
        pc_open = self._scan_host_ports("127.0.0.1", pc_ports_list, timeout=0.07 if hard else 0.2, workers=200 if hard else 30)

        # 2) LAN /24 sweep
        if on_progress:
            on_progress(f"A descobrir dispositivos em {prefix}0/24...")
        hosts = {}
        lan_ips = [f"{prefix}{i}" for i in range(1, 255)]
        quick_probe = [80, 443, 445, 22, 135, 3389, 8080, 2121]

        def check_lan_host(ip):
            if self.stop_event.is_set():
                return
            hits = []
            for p in quick_probe:
                try:
                    with socket.create_connection((ip, p), timeout=0.18):
                        hits.append(p)
                except OSError:
                    pass
            if hits:
                full = self._scan_host_ports(ip, COMMON_PORTS, timeout=0.22, workers=20)
                try:
                    rdns = socket.gethostbyaddr(ip)[0]
                except Exception:
                    rdns = ""
                hosts[ip] = {"ip": ip, "hostname": rdns, "ports": full, "banners": {}, "notes": [], "risks": []}

        with concurrent.futures.ThreadPoolExecutor(max_workers=64) as ex:
            ex.map(check_lan_host, lan_ips)

        # Incluir PC local no mapa
        hosts["127.0.0.1"] = {
            "ip": "127.0.0.1",
            "hostname": f"{info['hostname']} (Este PC)",
            "ports": pc_open,
            "banners": {},
            "notes": [],
            "risks": [],
        }

        # 3) Banners, riscos e HTTP paths (report-only)
        if on_progress:
            on_progress("A recolher banners e verificar riscos de exposição...")
        for ip, h in hosts.items():
            if self.stop_event.is_set():
                break
            for p in h["ports"]:
                if p in PORT_RISKS:
                    h["risks"].append(f"Porta {p}: {PORT_RISKS[p]}")
                if p in COMMON_PORTS:
                    b = self._grab_banner(ip, p)
                    if b:
                        h["banners"][str(p)] = b
                if cfg.get("check_http_paths") and p in (80, 443, 8000, 8080, 8443):
                    h["notes"].extend(self._check_http_admin_and_js(ip, p, check_js=bool(cfg.get("check_js_secrets"))))

        return {
            "ts": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "mode": "HARD" if hard else "RÁPIDO",
            "info": info,
            "hosts": hosts,
        }

    @staticmethod
    def diff_baseline(current: dict, state_path: str = SENTINELA_STATE_FILE) -> dict:
        prev = {}
        if os.path.isfile(state_path):
            try:
                with open(state_path, "r", encoding="utf-8") as f:
                    prev = json.load(f)
            except Exception:
                prev = {}
        prev_hosts = prev.get("hosts") or {}
        cur_hosts = current.get("hosts") or {}

        changes = []
        for ip, h in sorted(cur_hosts.items()):
            if ip not in prev_hosts:
                changes.append(f"🆕 Novo dispositivo na rede: {ip} ({h.get('hostname') or 'sem nome'}) portas={h['ports']}")
            else:
                old_p = set(prev_hosts[ip].get("ports") or [])
                new_p = set(h.get("ports") or [])
                added = sorted(new_p - old_p)
                removed = sorted(old_p - new_p)
                if added:
                    changes.append(f"⚠ Novas portas abertas em {ip}: {added}")
                if removed:
                    changes.append(f"ℹ Portas fechadas em {ip}: {removed}")
        for ip in sorted(prev_hosts.keys()):
            if ip not in cur_hosts:
                changes.append(f"⚪ Dispositivo saiu da rede: {ip}")

        with open(state_path, "w", encoding="utf-8") as f:
            json.dump({"ts": current["ts"], "hosts": cur_hosts}, f, indent=2, ensure_ascii=False)

        return {"has_prev": bool(prev_hosts), "changes": changes}

    @staticmethod
    def format_markdown(scan_res: dict, diff_res: dict) -> str:
        info = scan_res["info"]
        lines = [
            f"# Relatório Sentinela AmX ({scan_res['mode']})",
            f"- **Data/Hora:** {scan_res['ts']}",
            f"- **Máquina:** {info['hostname']} ({info['os']}) | IP: `{info['local_ip']}` | Sub-rede: `{info['subnet']}`",
            f"- **Internet:** {'Online' if info['internet'] else 'Offline'}",
            f"- **Hosts detetados:** {len(scan_res['hosts'])}",
            "",
        ]
        if diff_res["changes"]:
            lines.append("## Alterações face à baseline")
            lines.extend(f"- {c}" for c in diff_res["changes"])
            lines.append("")
        elif diff_res["has_prev"]:
            lines.append("## Alterações face à baseline\n- Nenhuma alteração detetada.\n")

        lines.append("## Detalhe por Host")
        for ip, h in sorted(scan_res["hosts"].items()):
            lines.append(f"### {ip} — {h.get('hostname') or 'sem hostname'}")
            lines.append(f"- Portas abertas: `{h['ports']}`")
            for r in h.get("risks") or []:
                lines.append(f"- **AVISO:** {r}")
            for p, b in (h.get("banners") or {}).items():
                lines.append(f"- Banner `{p}`: `{b}`")
            for n in h.get("notes") or []:
                lines.append(f"- Nota Web: {n}")
            lines.append("")
        return "\n".join(lines)

    @staticmethod
    def save_report(md_text: str, output_dir: str) -> str:
        os.makedirs(output_dir, exist_ok=True)
        fname = f"sentinela_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        path = os.path.join(output_dir, fname)
        with open(path, "w", encoding="utf-8") as f:
            f.write(md_text)
        return path

    @staticmethod
    def send_webhook(url: str, scan_res: dict, diff_res: dict) -> tuple:
        if not url or not url.startswith("https://discord.com/api/webhooks/"):
            return False, "URL de webhook Discord inválido"
        risks = []
        for ip, h in scan_res["hosts"].items():
            for r in h.get("risks") or []:
                risks.append(f"`{ip}` {r}")
        desc_parts = []
        if diff_res["changes"]:
            desc_parts.append("**Alterações detetadas:**\n" + "\n".join(f"• {c}" for c in diff_res["changes"][:15]))
        if risks:
            desc_parts.append("**Avisos de Exposição:**\n" + "\n".join(f"• {r}" for r in risks[:15]))
        if not desc_parts:
            desc_parts.append("Sem alterações nem riscos críticos detetados.")

        embed = {
            "title": f"🛡 Sentinela AmX ({scan_res['mode']}) — {scan_res['info']['hostname']}",
            "color": 0xFF3B5C if risks else (0xFFB700 if diff_res["changes"] else 0x00FF88),
            "description": "\n\n".join(desc_parts)[:3900],
            "fields": [
                {"name": "IP Local", "value": f"`{scan_res['info']['local_ip']}`", "inline": True},
                {"name": "Hosts na LAN", "value": str(len(scan_res["hosts"])), "inline": True},
                {"name": "Data", "value": f"`{scan_res['ts']}`", "inline": True},
            ],
            "footer": {"text": "AmX Sentinela (Report-Only)"},
        }
        payload = {"username": "AMX Sentinela", "embeds": [embed]}
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "AMX-Sentinela/1.0"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as r:
                r.read()
            return True, "Webhook enviado ✓"
        except Exception as exc:
            return False, str(exc)


# ── Interface Gráfica (Tab para o SpooferPage e Janela Standalone) ──────────

class SentinelaWidget(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.cfg = load_sentinela_config()
        self.stop_event = threading.Event()
        self.engine = SentinelaEngine(self.stop_event)
        self._watching = False
        self._busy = False

        self._build_ui()

    def _build_ui(self):
        tk.Label(self, text="SENTINELA DE SEGURANÇA (LOCAL + REDE LAN)", bg=BG, fg=ACCENT, font=(FONT_MONO, 11, "bold")).pack(anchor="w", padx=10, pady=(8, 2))
        tk.Label(self, text="Inspeção report-only da tua rede /24 e PC local (127.0.0.1). Configura envio por Webhook e/ou gravação local.", bg=BG, fg=TEXT_DIM, font=(FONT_MONO, 7)).pack(anchor="w", padx=10, pady=(0, 6))

        # ── Painel de Configuração de Saída & Vigilância ──
        cfg_box = tk.Frame(self, bg=PANEL_BG, highlightthickness=1, highlightbackground=ACCENT_DIM)
        cfg_box.pack(fill="x", padx=10, pady=4, ipady=6)

        r1 = tk.Frame(cfg_box, bg=PANEL_BG)
        r1.pack(fill="x", padx=10, pady=3)
        self.wh_en_var = tk.BooleanVar(value=bool(self.cfg.get("webhook_enabled")))
        tk.Checkbutton(r1, text="Enviar por Discord Webhook:", variable=self.wh_en_var, bg=PANEL_BG, fg=TEXT, selectcolor=BG, font=(FONT_MONO, 8, "bold")).pack(side="left")
        self.wh_url_var = tk.StringVar(value=str(self.cfg.get("webhook_url", "")))
        self.wh_entry = tk.Entry(r1, textvariable=self.wh_url_var, bg=BG, fg=TEXT, font=(FONT_MONO, 8), relief="flat", show="●", highlightthickness=1, highlightbackground=ACCENT_DIM)
        self.wh_entry.pack(side="left", fill="x", expand=True, padx=6, ipady=3)
        self._wh_vis = False
        tk.Button(r1, text="👁", command=self._toggle_wh_vis, bg=BTN_BG, fg=TEXT, relief="flat", width=3, cursor="hand2").pack(side="left", padx=2)
        b_tw = tk.Button(r1, text="🧪 TESTAR", command=self._test_webhook)
        b_tw.pack(side="left", padx=3, ipady=2, ipadx=6)
        style_btn(b_tw)

        r2 = tk.Frame(cfg_box, bg=PANEL_BG)
        r2.pack(fill="x", padx=10, pady=3)
        self.save_local_var = tk.BooleanVar(value=bool(self.cfg.get("save_local", True)))
        tk.Checkbutton(r2, text="Guardar relatórios no PC:", variable=self.save_local_var, bg=PANEL_BG, fg=TEXT, selectcolor=BG, font=(FONT_MONO, 8, "bold")).pack(side="left")
        self.out_dir_var = tk.StringVar(value=str(self.cfg.get("output_dir", SENTINELA_DEFAULT_OUT)))
        tk.Entry(r2, textvariable=self.out_dir_var, bg=BG, fg=TEXT, font=(FONT_MONO, 8), relief="flat", highlightthickness=1, highlightbackground=ACCENT_DIM).pack(side="left", fill="x", expand=True, padx=6, ipady=3)
        b_dir = tk.Button(r2, text="📂 PASTA", command=self._pick_dir)
        b_dir.pack(side="left", padx=3, ipady=2, ipadx=6)
        style_btn(b_dir)

        r3 = tk.Frame(cfg_box, bg=PANEL_BG)
        r3.pack(fill="x", padx=10, pady=3)
        self.only_changes_var = tk.BooleanVar(value=bool(self.cfg.get("only_changes", True)))
        tk.Checkbutton(r3, text="Só alertar no Webhook quando houver alterações (diff)", variable=self.only_changes_var, bg=PANEL_BG, fg=TEXT, selectcolor=BG, font=(FONT_MONO, 8)).pack(side="left")

        tk.Label(r3, text="Intervalo Watch (s):", bg=PANEL_BG, fg=TEXT_DIM, font=(FONT_MONO, 8)).pack(side="left", padx=(12, 4))
        self.interval_var = tk.StringVar(value=str(self.cfg.get("watch_interval_sec", 300)))
        ttk.Combobox(r3, textvariable=self.interval_var, values=["60", "300", "900", "1800", "3600"], width=6, state="readonly").pack(side="left")

        b_save_cfg = tk.Button(r3, text="💾 GUARDAR CONFIG", command=self._save_cfg)
        b_save_cfg.pack(side="right", padx=4, ipady=2, ipadx=8)
        style_btn(b_save_cfg)

        # ── Botões de Ação ──
        act = tk.Frame(self, bg=BG)
        act.pack(fill="x", padx=10, pady=4)
        for txt, cmd in [
            ("🔌 TESTAR LIGAÇÃO", self._do_test_conn),
            ("⚡ SCAN RÁPIDO (LAN+PC)", lambda: self._run_scan(hard=False)),
            ("🛡 SCAN COMPLETO (--HARD)", lambda: self._run_scan(hard=True)),
            ("👁 WATCH (INICIAR/PARAR)", self._toggle_watch),
            ("⏹ PARAR", lambda: self.stop_event.set()),
            ("📦 GUARDAR PROGRAMA NO PC", self._export_standalone_pc),
        ]:
            b = tk.Button(act, text=txt, command=cmd)
            b.pack(side="left", padx=2, ipady=4, fill="x", expand=True)
            style_btn(b)
            b.configure(font=(FONT_MONO, 7, "bold"))

        self.status_lbl = tk.Label(self, text="Pronto.", bg=BG, fg="#00ff88", font=(FONT_MONO, 8, "bold"), anchor="w")
        self.status_lbl.pack(fill="x", padx=10)

        # ── Tabela de Hosts + Consola de Relatório ──
        split = tk.PanedWindow(self, orient="horizontal", bg=BG, sashwidth=6)
        split.pack(fill="both", expand=True, padx=10, pady=(4, 8))

        left = tk.Frame(split, bg=PANEL_BG, highlightthickness=1, highlightbackground=ACCENT_DIM)
        split.add(left, stretch="always")
        sb = ttk.Scrollbar(left, orient="vertical")
        self.tree = ttk.Treeview(left, columns=("ip", "host", "portas", "avisos"), show="headings", yscrollcommand=sb.set)
        sb.configure(command=self.tree.yview)
        for c, w in (("ip", 110), ("host", 150), ("portas", 160), ("avisos", 140)):
            self.tree.heading(c, text=c.upper())
            self.tree.column(c, width=w, anchor="w")
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        self.report_box = scrolledtext.ScrolledText(split, bg="#080d14", fg=TEXT, font=(FONT_MONO, 8), relief="flat", width=48)
        split.add(self.report_box, stretch="always")

    def _toggle_wh_vis(self):
        self._wh_vis = not self._wh_vis
        self.wh_entry.configure(show="" if self._wh_vis else "●")

    def _pick_dir(self):
        d = filedialog.askdirectory(parent=self)
        if d:
            self.out_dir_var.set(d)

    def _save_cfg(self, quiet=False):
        self.cfg.update({
            "webhook_enabled": bool(self.wh_en_var.get()),
            "webhook_url": self.wh_url_var.get().strip(),
            "save_local": bool(self.save_local_var.get()),
            "output_dir": self.out_dir_var.get().strip() or SENTINELA_DEFAULT_OUT,
            "only_changes": bool(self.only_changes_var.get()),
            "watch_interval_sec": int(self.interval_var.get() or 300),
        })
        save_sentinela_config(self.cfg)
        if not quiet:
            self.status_lbl.configure(text="✅ Configuração da Sentinela guardada.", fg="#00ff88")

    def _test_webhook(self):
        url = self.wh_url_var.get().strip()
        if not url.startswith("https://discord.com/api/webhooks/"):
            messagebox.showwarning("Webhook", "Indica um URL de webhook Discord válido.", parent=self)
            return
        fake_res = {"ts": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "mode": "TESTE", "info": self.engine.test_connectivity(), "hosts": {}}
        ok, msg = SentinelaEngine.send_webhook(url, fake_res, {"has_prev": False, "changes": ["Teste de ligação da Sentinela AmX."]})
        messagebox.showinfo("Webhook", msg, parent=self) if ok else messagebox.showerror("Webhook", msg, parent=self)

    def _do_test_conn(self):
        info = self.engine.test_connectivity()
        self.report_box.delete("1.0", "end")
        self.report_box.insert("1.0", json.dumps(info, indent=2, ensure_ascii=False))

    def _execute_cycle(self, hard: bool):
        self._save_cfg(quiet=True)
        self.stop_event.clear()
        res = self.engine.scan(hard=hard, cfg=self.cfg, on_progress=lambda m: self.after(0, lambda msg=m: self.status_lbl.configure(text=msg, fg=ACCENT)) if self.winfo_exists() else None)
        diff = self.engine.diff_baseline(res)
        md = self.engine.format_markdown(res, diff)

        saved_path = ""
        if self.cfg.get("save_local"):
            saved_path = self.engine.save_report(md, self.cfg.get("output_dir") or SENTINELA_DEFAULT_OUT)

        wh_msg = ""
        if self.cfg.get("webhook_enabled") and self.cfg.get("webhook_url"):
            should_send = (not self.cfg.get("only_changes")) or (not diff["has_prev"]) or bool(diff["changes"])
            if should_send:
                _ok, wh_msg = self.engine.send_webhook(self.cfg["webhook_url"], res, diff)
            else:
                wh_msg = "Webhook omitido (sem alterações)"

        def ui():
            if not self.winfo_exists():
                return
            self.tree.delete(*self.tree.get_children())
            for ip, h in sorted(res["hosts"].items()):
                self.tree.insert("", "end", values=(ip, h.get("hostname") or "—", str(h["ports"]), f"{len(h.get('risks') or [])} risco(s)"))
            self.report_box.delete("1.0", "end")
            self.report_box.insert("1.0", md)
            extra = (f" | Guardado: {os.path.basename(saved_path)}" if saved_path else "") + (f" | {wh_msg}" if wh_msg else "")
            self.status_lbl.configure(text=f"✓ Scan {res['mode']} concluído ({len(res['hosts'])} hosts){extra}", fg="#00ff88")

        self.after(0, ui)

    def _run_scan(self, hard: bool):
        if self._busy:
            return
        self._busy = True

        def work():
            try:
                self._execute_cycle(hard=hard)
            finally:
                self._busy = False

        threading.Thread(target=work, daemon=True).start()

    def _toggle_watch(self):
        if self._watching:
            self._watching = False
            self.stop_event.set()
            self.status_lbl.configure(text="Vigilância periódica parada.", fg=TEXT_DIM)
            return
        self._watching = True
        self._save_cfg(quiet=True)
        interval = max(30, int(self.cfg.get("watch_interval_sec") or 300))

        def loop():
            while self._watching:
                self._execute_cycle(hard=False)
                if self.stop_event.wait(interval) and not self._watching:
                    break
                self.stop_event.clear()

        threading.Thread(target=loop, daemon=True).start()
        self.status_lbl.configure(text=f"👁 Vigilância ativa (ciclo a cada {interval}s)...", fg="#00ff88")

    def _export_standalone_pc(self):
        """Copia este programa + sentinela_config.json para uma pasta escolhida no PC."""
        dest = filedialog.askdirectory(title="Pasta no PC para guardar o programa Sentinela", parent=self)
        if not dest:
            return
        self._save_cfg(quiet=True)
        src_py = os.path.abspath(__file__)
        dst_py = os.path.join(dest, "vigia_sentinela.py")
        dst_cfg = os.path.join(dest, "sentinela_config.json")
        shutil.copy2(src_py, dst_py)
        save_sentinela_config(self.cfg, path=dst_cfg)
        messagebox.showinfo(
            "Programa Guardado",
            f"Programa Sentinela guardado em:\n{dst_py}\n\n"
            f"Podes abrir com interface gráfica:\n  python vigia_sentinela.py\n"
            f"Ou correr em terminal:\n  python vigia_sentinela.py scan --hard\n  python vigia_sentinela.py watch",
            parent=self,
        )


def _cli_main():
    cmd = sys.argv[1].lower()
    hard = "--hard" in sys.argv
    cfg = load_sentinela_config()
    eng = SentinelaEngine()
    if cmd == "test":
        print(json.dumps(eng.test_connectivity(), indent=2, ensure_ascii=False))
    elif cmd == "scan":
        res = eng.scan(hard=hard, cfg=cfg, on_progress=print)
        diff = eng.diff_baseline(res)
        md = eng.format_markdown(res, diff)
        print(md)
        if cfg.get("save_local"):
            print("Guardado:", eng.save_report(md, cfg.get("output_dir") or SENTINELA_DEFAULT_OUT))
        if cfg.get("webhook_enabled") and cfg.get("webhook_url"):
            print("Webhook:", eng.send_webhook(cfg["webhook_url"], res, diff))
    elif cmd == "watch":
        iv = max(30, int(cfg.get("watch_interval_sec") or 300))
        print(f"Sentinela watch ativo (intervalo {iv}s). Ctrl+C para sair.")
        while True:
            res = eng.scan(hard=False, cfg=cfg)
            diff = eng.diff_baseline(res)
            if diff["changes"] or not diff["has_prev"]:
                md = eng.format_markdown(res, diff)
                print(md)
                if cfg.get("save_local"):
                    eng.save_report(md, cfg.get("output_dir") or SENTINELA_DEFAULT_OUT)
                if cfg.get("webhook_enabled") and cfg.get("webhook_url"):
                    eng.send_webhook(cfg["webhook_url"], res, diff)
            time.sleep(iv)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1].lower() in ("test", "scan", "watch"):
        _cli_main()
    else:
        root = tk.Tk()
        root.title("AmX // Sentinela de Segurança (VigilanciaPC Pro)")
        root.geometry("1040x680")
        root.configure(bg=BG)
        SentinelaWidget(root).pack(fill="both", expand=True)
        root.mainloop()