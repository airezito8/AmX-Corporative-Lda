#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
amx_online_tracker.py — Monitor de Utilizadores Online (KeyAuth + API Key + Discord)
- Consulta utilizadores online ao abrir e de hora a hora (3600s).
- Envia relatório automático para Discord Webhook configurado em api_config.json
  ou na variável de ambiente AMX_DISCORD_WEBHOOK (sem hardcoded secrets).
- Compatível com o main app (OnlineTrackerService) e executável standalone.
"""

import datetime
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import tkinter as tk
from tkinter import messagebox, scrolledtext

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
try:
    import storage as _storage
    _storage.init(os.path.join(BASE_DIR, "app_data.db"))
except Exception:
    _storage = None
API_CONFIG_FILE = os.path.join(BASE_DIR, "api_config.json")
APP_VERSION = "2.3.19"

# Usa os mesmos parâmetros KeyAuth da tua app (podes sobrepor por env)
DEFAULT_KEYAUTH = {
    "enabled": True,
    "name": os.environ.get("AMX_KA_NAME", "osinitAires"),
    "ownerid": os.environ.get("AMX_KA_OWNERID", "rgmaT5CstA"),
    "secret": os.environ.get("AMX_KA_SECRET", ""),
    "version": "1.0",
    "api_url": "https://keyauth.win/api/1.2/",
}

BG = "#05080d"
PANEL_BG = "#0b0f16"
ACCENT = "#00e5ff"
ACCENT_DIM = "#0a2e36"
TEXT = "#d8f8ff"
TEXT_DIM = "#5e7a85"
BTN_BG = "#0e1620"
ERROR = "#ff3b5c"
FONT_MONO = "Consolas"


def load_api_cfg() -> dict:
    # Tenta storage (BD) primeiro
    try:
        if _storage is not None and _storage.exists(os.path.basename(API_CONFIG_FILE)):
            data = _storage.get(os.path.basename(API_CONFIG_FILE), None)
            if isinstance(data, dict):
                data.setdefault("presence_api", {"url": "", "api_key": ""})
                data.setdefault("settings", {"notifications": True, "hourly_online_report": True, "timeout": 10})
                hooks = data.setdefault("discord_webhooks", {})
                hooks.setdefault("general_logs", {"name": "📝 Logs Gerais", "url": "", "enabled": True})
                return data
    except Exception:
        pass
    if os.path.isfile(API_CONFIG_FILE):
        try:
            with open(API_CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {
        "discord_webhooks": {
            "general_logs": {"name": "📝 Logs Gerais", "url": "", "enabled": True},
        },
        "presence_api": {"url": "", "api_key": ""},
        "settings": {"notifications": True, "hourly_online_report": True, "timeout": 10},
    }


def save_api_cfg(cfg: dict):
    cfg["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(API_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception:
        pass
    try:
        if _storage is not None:
            _storage.put(os.path.basename(API_CONFIG_FILE), cfg)
    except Exception:
        pass


def get_discord_webhook(cfg: dict) -> str:
    env_url = os.environ.get("AMX_DISCORD_WEBHOOK", "").strip()
    if env_url.startswith("https://discord.com/api/webhooks/"):
        return env_url
    hooks = cfg.get("discord_webhooks") or {}
    for key in ("general_logs", "login_success", "system_startup"):
        entry = hooks.get(key) or {}
        if entry.get("enabled", True) and str(entry.get("url", "")).startswith("https://discord.com/api/webhooks/"):
            return str(entry["url"]).strip()
    return ""


def set_discord_webhook(url: str, enabled: bool = True):
    cfg = load_api_cfg()
    hooks = cfg.setdefault("discord_webhooks", {})
    hooks.setdefault("general_logs", {"name": "📝 Logs Gerais", "url": "", "enabled": True})
    hooks["general_logs"]["url"] = url.strip()
    hooks["general_logs"]["enabled"] = bool(enabled)
    cfg.setdefault("settings", {})["notifications"] = True
    cfg["settings"]["hourly_online_report"] = True
    save_api_cfg(cfg)


class KeyAuthOnlineClient:
    """Cliente leve apenas para iniciar sessão e ler utilizadores online (fetchStats / fetchOnline)."""

    def __init__(self, name, ownerid, secret="", version="1.0", api_url="https://keyauth.win/api/1.2/"):
        self.name = name
        self.ownerid = ownerid
        self.secret = secret
        self.version = version
        self.api_url = api_url.rstrip("/") + "/"
        self.sessionid = ""
        self.initialized = False
        self.last_error = ""

    def _post(self, payload: dict, timeout: int = 10) -> dict:
        body = urllib.parse.urlencode(payload).encode("utf-8")
        req = urllib.request.Request(
            self.api_url,
            data=body,
            headers={"User-Agent": "AMX-OnlineTracker/1.0", "Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))

    def init(self) -> bool:
        payload = {"type": "init", "ver": self.version, "name": self.name, "ownerid": self.ownerid}
        if self.secret:
            payload["secret"] = self.secret
        try:
            resp = self._post(payload)
            if resp.get("success"):
                self.sessionid = str(resp.get("sessionid") or "")
                self.initialized = True
                self.last_error = ""
                return True
            self.last_error = str(resp.get("message") or "init falhou")
        except Exception as exc:
            self.last_error = str(exc)
        return False

    def fetch_stats(self):
        if not self.initialized and not self.init():
            return None
        try:
            resp = self._post({
                "type": "fetchStats",
                "sessionid": self.sessionid,
                "name": self.name,
                "ownerid": self.ownerid,
            })
            if not resp.get("success"):
                # sessão pode ter expirado; tenta re-iniciar uma vez
                self.initialized = False
                if not self.init():
                    return None
                resp = self._post({
                    "type": "fetchStats",
                    "sessionid": self.sessionid,
                    "name": self.name,
                    "ownerid": self.ownerid,
                })
            if resp.get("success"):
                info = resp.get("appinfo") or resp.get("appInfo") or {}
                return {
                    "online_count": int(info.get("numOnlineUsers") or 0),
                    "total_users": int(info.get("numUsers") or 0),
                    "total_keys": int(info.get("numKeys") or 0),
                }
            self.last_error = str(resp.get("message") or "fetchStats falhou")
        except Exception as exc:
            self.last_error = str(exc)
        return None

    def fetch_online(self) -> list:
        if not self.initialized and not self.init():
            return []
        try:
            resp = self._post({
                "type": "fetchOnline",
                "sessionid": self.sessionid,
                "name": self.name,
                "ownerid": self.ownerid,
            })
            if resp.get("success"):
                users = resp.get("users") or []
                return [str(u.get("credential") or "sessão") for u in users if isinstance(u, dict)]
        except Exception:
            pass
        return []


class OnlineTrackerService:
    """Serviço assíncrono: consulta online ao abrir + hora a hora + notifica Discord."""

    def __init__(self, username: str = "operador", keyauth_cfg: dict = None, on_update=None):
        self.username = username
        self.ka_cfg = dict(DEFAULT_KEYAUTH, **(keyauth_cfg or {}))
        self.on_update = on_update
        self._ka = None
        self._stop = threading.Event()
        self._last_discord_sent = 0.0
        self.last_snapshot = {
            "online_count": 1,
            "total_users": 0,
            "online_users": [],
            "source": "sessão local",
            "timestamp": "",
            "discord_sent": False,
            "discord_status": "não enviado",
        }

    def query_online(self) -> dict:
        cfg = load_api_cfg()
        pres = cfg.get("presence_api") or {}
        api_url = str(pres.get("url") or "").strip()
        api_key = str(pres.get("api_key") or "").strip()

        online_count = 1
        total_users = 0
        online_users = []
        source = "sessão local"

        # 1) API custom com X-API-Key (se configurada)
        if api_url.startswith(("http://", "https://")):
            try:
                body = json.dumps({"user": self.username, "version": APP_VERSION}).encode("utf-8")
                hdrs = {"Content-Type": "application/json", "User-Agent": "AMX-OnlineTracker/1.0"}
                if api_key:
                    hdrs["X-API-Key"] = api_key
                    hdrs["Authorization"] = f"Bearer {api_key}"
                req = urllib.request.Request(api_url, data=body, headers=hdrs, method="POST")
                with urllib.request.urlopen(req, timeout=10) as r:
                    data = json.loads(r.read().decode("utf-8", "replace"))
                online_count = max(1, int(data.get("online_count") or len(data.get("users") or []) or 1))
                total_users = int(data.get("total_users") or 0)
                online_users = [str(u) for u in (data.get("users") or [])]
                source = "API Custom"
            except Exception:
                pass

        # 2) KeyAuth nativo (fetchStats + fetchOnline)
        if source == "sessão local" and self.ka_cfg.get("enabled") and self.ka_cfg.get("name") and self.ka_cfg.get("ownerid"):
            if self._ka is None:
                self._ka = KeyAuthOnlineClient(
                    name=self.ka_cfg["name"],
                    ownerid=self.ka_cfg["ownerid"],
                    secret=self.ka_cfg.get("secret", ""),
                    version=self.ka_cfg.get("version", "1.0"),
                    api_url=self.ka_cfg.get("api_url", "https://keyauth.win/api/1.2/"),
                )
            stats = self._ka.fetch_stats()
            users = self._ka.fetch_online()
            if stats is not None:
                online_count = max(int(stats.get("online_count") or 0), len(users), 1)
                total_users = int(stats.get("total_users") or 0)
                online_users = users
                source = "KeyAuth"

        snap = {
            "online_count": online_count,
            "total_users": total_users,
            "online_users": online_users[:25],
            "source": source,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "discord_sent": False,
            "discord_status": "ignorado",
        }
        self.last_snapshot = snap
        return snap

    def send_discord_report(self, snap: dict, reason: str = "Atualização Horária"):
        cfg = load_api_cfg()
        settings = cfg.get("settings") or {}
        if not settings.get("notifications", True):
            return False, "Notificações desativadas em api_config.json"
        webhook = get_discord_webhook(cfg)
        if not webhook:
            return False, "Nenhum Discord Webhook configurado em api_config.json"

        users_preview = ", ".join(snap.get("online_users") or []) or "—"
        if len(users_preview) > 500:
            users_preview = users_preview[:497] + "..."

        embed = {
            "title": f"🟢 AmX Corporative — {reason}",
            "color": 0x00FF88 if snap["online_count"] > 1 else 0x00E5FF,
            "fields": [
                {"name": "👥 Online Agora", "value": f"**{snap['online_count']}** utilizador(es)", "inline": True},
                {"name": "📋 Total Registados", "value": str(snap.get("total_users") or "—"), "inline": True},
                {"name": "📡 Fonte", "value": snap.get("source", "—"), "inline": True},
                {"name": "👤 Sessão Atual", "value": f"`{self.username}` (v{APP_VERSION})", "inline": True},
                {"name": "🕒 Hora", "value": f"`{snap.get('timestamp')}`", "inline": True},
                {"name": "🛰 Sessões Ativas", "value": users_preview, "inline": False},
            ],
            "footer": {"text": "AmX Corporative Lda — Monitor Online"},
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        payload = {"username": "AMX Monitor Online", "embeds": [embed]}
        try:
            req = urllib.request.Request(
                webhook,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "AMX-OnlineTracker/1.0"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=int(settings.get("timeout", 10))) as r:
                r.read()
            self._last_discord_sent = time.time()
            return True, "Enviado para o Discord ✓"
        except urllib.error.HTTPError as exc:
            return False, f"HTTP {exc.code}: {exc.read().decode('utf-8', 'replace')[:180]}"
        except Exception as exc:
            return False, str(exc)

    def check_and_notify_async(self, reason: str = "Abertura do Programa", send_discord: bool = True):
        def worker():
            snap = self.query_online()
            if send_discord:
                ok, msg = self.send_discord_report(snap, reason=reason)
                snap["discord_sent"] = ok
                snap["discord_status"] = msg
            if self.on_update:
                try:
                    self.on_update(snap)
                except Exception:
                    pass

        threading.Thread(target=worker, daemon=True).start()

    def start_hourly_loop(self, interval_seconds: int = 3600):
        self._stop.clear()

        def loop():
            self.check_and_notify_async(reason="Programa Iniciado", send_discord=True)
            while not self._stop.wait(interval_seconds):
                self.check_and_notify_async(reason="Relatório Hora a Hora", send_discord=True)

        threading.Thread(target=loop, daemon=True).start()

    def stop(self):
        self._stop.set()


# ── Interface Standalone para Configurar, Testar e Monitorizar ─────────────

class OnlineTrackerWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AmX // Monitor de Utilizadores Online + Discord")
        self.geometry("720x520")
        self.configure(bg=BG)

        tk.Label(self, text="MONITOR DE UTILIZADORES ONLINE (AO ABRIR + HORA A HORA)", bg=BG, fg=ACCENT, font=(FONT_MONO, 11, "bold")).pack(anchor="w", padx=16, pady=(14, 4))
        tk.Label(self, text="O webhook fica guardado localmente em api_config.json (nunca em claro no código).", bg=BG, fg=TEXT_DIM, font=(FONT_MONO, 8)).pack(anchor="w", padx=16, pady=(0, 10))

        box = tk.Frame(self, bg=PANEL_BG, highlightthickness=1, highlightbackground=ACCENT_DIM)
        box.pack(fill="x", padx=16, pady=4, ipady=8)

        tk.Label(box, text="DISCORD WEBHOOK URL:", bg=PANEL_BG, fg=ACCENT, font=(FONT_MONO, 8, "bold")).pack(anchor="w", padx=12, pady=(6, 2))
        row = tk.Frame(box, bg=PANEL_BG)
        row.pack(fill="x", padx=12)
        self.wh_var = tk.StringVar(value=get_discord_webhook(load_api_cfg()))
        tk.Entry(row, textvariable=self.wh_var, bg=BG, fg=TEXT, font=(FONT_MONO, 9), relief="flat", show="●",
                 highlightthickness=1, highlightbackground=ACCENT_DIM).pack(side="left", fill="x", expand=True, ipady=4)

        b_save = tk.Button(row, text="💾 GUARDAR WEBHOOK", command=self._save_wh, bg=BTN_BG, fg=ACCENT, font=(FONT_MONO, 8, "bold"), relief="flat", padx=10, cursor="hand2")
        b_save.pack(side="left", padx=(6, 0), ipady=4)

        self.count_lbl = tk.Label(self, text="🟢  A aguardar consulta...", bg=BG, fg="#00ff88", font=(FONT_MONO, 13, "bold"))
        self.count_lbl.pack(anchor="w", padx=16, pady=(12, 6))

        btns = tk.Frame(self, bg=BG)
        btns.pack(fill="x", padx=16, pady=4)
        for txt, cmd in [
            ("🔄 ATUALIZAR AGORA", lambda: self.tracker.check_and_notify_async("Consulta Manual", send_discord=False)),
            ("📤 ENVIAR PARA DISCORD AGORA", lambda: self.tracker.check_and_notify_async("Teste Manual", send_discord=True)),
        ]:
            b = tk.Button(btns, text=txt, command=cmd, bg=BTN_BG, fg=ACCENT, font=(FONT_MONO, 8, "bold"), relief="flat", padx=12, pady=6, cursor="hand2")
            b.pack(side="left", padx=(0, 8))

        self.log = scrolledtext.ScrolledText(self, bg=PANEL_BG, fg=TEXT, font=(FONT_MONO, 9), relief="flat", highlightthickness=1, highlightbackground=ACCENT_DIM)
        self.log.pack(fill="both", expand=True, padx=16, pady=(6, 14))

        self.tracker = OnlineTrackerService(username="admin", on_update=lambda s: self.after(0, lambda snap=s: self._on_snap(snap)))
        self.tracker.start_hourly_loop(interval_seconds=3600)
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _save_wh(self):
        u = self.wh_var.get().strip()
        if u and not u.startswith("https://discord.com/api/webhooks/"):
            messagebox.showwarning("Webhook", "O URL deve começar por https://discord.com/api/webhooks/")
            return
        set_discord_webhook(u, enabled=bool(u))
        messagebox.showinfo("Guardado", "Webhook guardado em api_config.json.")

    def _on_snap(self, snap: dict):
        n = snap["online_count"]
        self.count_lbl.configure(text=f"🟢  {n} utilizador(es) online ({snap['source']} · {snap['timestamp']})")
        self.log.insert("end", f"[{snap['timestamp']}] Online={n} | Total={snap['total_users']} | Fonte={snap['source']} | Discord={snap['discord_status']}\n")
        if snap.get("online_users"):
            self.log.insert("end", f"   Sessões: {', '.join(snap['online_users'])}\n")
        self.log.see("end")

    def _close(self):
        self.tracker.stop()
        self.destroy()


if __name__ == "__main__":
    OnlineTrackerWindow().mainloop()