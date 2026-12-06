#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
amx_free_auth.py — Sistema de Login & Registo Simples (Edição Free) para AmX Corporative Lda
- Registo e Login apenas com Nome + Palavra-passe (PBKDF2-HMAC-SHA256).
- Integração nativa com storage.py (app_data.db), users.json, JWT (session_jwt.json),
  UsuarioPage, AdministracaoPage e Rede AmX (rede_aires_users.json).
"""

import base64
import datetime
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import time
import uuid
import tkinter as tk
from tkinter import messagebox

BASE_DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))

try:
    import storage as _storage
    _storage.init(os.path.join(BASE_DIR, "app_data.db"))
except Exception:
    _storage = None

USERS_FILE = os.path.join(BASE_DIR, "users.json")
SESSION_FILE = os.path.join(BASE_DIR, "session_jwt.json")
JWT_SECRET_FILE = os.path.join(BASE_DIR, "jwt_secret.key")
API_CONFIG_FILE = os.path.join(BASE_DIR, "api_config.json")
REDE_USERS_FILE = os.path.join(BASE_DIR, "rede_aires_users.json")
REDE_FOLLOWS_FILE = os.path.join(BASE_DIR, "rede_aires_follows.json")

BG = "#05080d"
PANEL_BG = "#0b0f16"
ACCENT = "#00e5ff"
ACCENT_DIM = "#0a2e36"
TEXT = "#d8f8ff"
TEXT_DIM = "#5e7a85"
ERROR = "#ff3b5c"
BTN_BG = "#0e1620"
BTN_HOVER = "#162230"
FONT_MONO = "Consolas"

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.\-]{3,32}$")


# ── Persistência compatível com storage.py + fallback atómico JSON ─────────

def _read_store(path: str, default):
    try:
        if _storage is not None:
            key = os.path.basename(path)
            if _storage.exists(key):
                val = _storage.get(key, None)
                if val is not None:
                    return val
    except Exception:
        pass
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def _write_store(path: str, data):
    wrote_db = False
    try:
        if _storage is not None:
            _storage.put(os.path.basename(path), data)
            wrote_db = True
    except Exception:
        wrote_db = False

    if not wrote_db:
        tmp = f"{path}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)


# ── Criptografia de Password + JWT HS256 (compatível com MainApp) ──────────

def hash_password(password: str, salt: str = None) -> str:
    if salt is None:
        salt = os.urandom(16).hex()
    h = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 100_000)
    return f"{salt}${h.hex()}"


def verify_password(stored: str, password: str) -> bool:
    if not stored or not password:
        return False
    stored = str(stored).strip()
    if "$" in stored:
        salt, _, expected = stored.partition("$")
        try:
            bytes.fromhex(salt)
        except ValueError:
            return False
        calc = hash_password(password, salt).partition("$")[2]
        return hmac.compare_digest(calc, expected)
    legacy = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(legacy, stored)


def _get_jwt_secret() -> str:
    cfg = _read_store(API_CONFIG_FILE, {})
    if isinstance(cfg, dict):
        sec = (cfg.get("jwt") or {}).get("secret") or cfg.get("jwt_secret")
        if sec and len(str(sec)) >= 32:
            return str(sec)
    if os.path.isfile(JWT_SECRET_FILE):
        try:
            with open(JWT_SECRET_FILE, "r", encoding="utf-8") as f:
                sec = f.read().strip()
            if len(sec) >= 32:
                return sec
        except OSError:
            pass
    sec = secrets.token_hex(32)
    try:
        fd = os.open(JWT_SECRET_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(sec)
    except OSError:
        pass
    return sec


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_dec(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def jwt_encode(payload: dict, ttl_hours: int = 24) -> str:
    sec = _get_jwt_secret()
    now = int(time.time())
    body = dict(payload)
    body.setdefault("iat", now)
    body.setdefault("exp", now + int(ttl_hours * 3600))
    body.setdefault("iss", "AMX-CORPORATIVE")
    h = _b64u(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    p = _b64u(json.dumps(body, separators=(",", ":")).encode())
    sig = hmac.new(sec.encode("utf-8"), f"{h}.{p}".encode("ascii"), hashlib.sha256).digest()
    return f"{h}.{p}.{_b64u(sig)}"


def jwt_decode(token: str):
    try:
        h, p, s = token.split(".")
        sec = _get_jwt_secret()
        expect = _b64u(hmac.new(sec.encode("utf-8"), f"{h}.{p}".encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(expect, s):
            return None
        payload = json.loads(_b64u_dec(p).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


# ── Serviço de Autenticação Free (Integrado com Users + Rede AmX) ──────────

class FreeAuthService:
    """Camada de autenticação local simples (Nome + Password) para a edição Free."""

    @staticmethod
    def load_users() -> dict:
        data = _read_store(USERS_FILE, {})
        return data if isinstance(data, dict) else {}

    @staticmethod
    def save_users(users: dict):
        _write_store(USERS_FILE, users)

    @staticmethod
    def sync_rede_amx_profile(username: str, display_name: str = None, role: str = "user"):
        """Garante que o utilizador registado aparece imediatamente na Rede AmX."""
        r_users = _read_store(REDE_USERS_FILE, {})
        if not isinstance(r_users, dict):
            r_users = {}
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if username not in r_users:
            r_users[username] = {
                "username": username,
                "display_name": display_name or username,
                "bio": "Membro AmX (Free)",
                "avatar": "",
                "status": "online",
                "role": role,
                "created_at": now,
                "verified": role == "admin",
            }
        else:
            r_users[username]["status"] = "online"
        _write_store(REDE_USERS_FILE, r_users)

        follows = _read_store(REDE_FOLLOWS_FILE, {})
        if not isinstance(follows, dict):
            follows = {}
        if username not in follows:
            follows[username] = []
            _write_store(REDE_FOLLOWS_FILE, follows)

    @classmethod
    def register(cls, username: str, password: str, confirm_password: str = None) -> tuple:
        uname = (username or "").strip()
        if not USERNAME_RE.match(uname):
            return False, "Nome inválido: usa 3 a 32 caracteres (letras, números, _, -, .).", None
        if not password or len(password) < 4:
            return False, "A palavra-passe deve ter pelo menos 4 caracteres.", None
        if confirm_password is not None and password != confirm_password:
            return False, "As palavras-passe não coincidem.", None

        users = cls.load_users()
        if any(existing.lower() == uname.lower() for existing in users):
            return False, f"O utilizador '{uname}' já está registado.", None

        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        role = "admin" if len(users) == 0 else "user"
        user_record = {
            "password": hash_password(password),
            "created_at": now,
            "last_login": "Nunca",
            "password_changed": now,
            "photo": "",
            "role": role,
            "edition": "free",
        }
        users[uname] = user_record
        cls.save_users(users)
        cls.sync_rede_amx_profile(uname, role=role)
        return True, f"Conta '{uname}' criada com sucesso ({role}).", user_record

    @classmethod
    def login(cls, username: str, password: str, remember: bool = True) -> tuple:
        uname = (username or "").strip()
        if not uname or not password:
            return False, "Preenche o nome e a palavra-passe.", None

        users = cls.load_users()
        # Lookup case-insensitive mantendo o nome original registado
        real_name = next((k for k in users if k.lower() == uname.lower()), None)
        if not real_name:
            return False, "Utilizador ou palavra-passe incorretos.", None

        rec = users[real_name]
        stored_hash = rec["password"] if isinstance(rec, dict) else str(rec)
        if not verify_password(stored_hash, password):
            return False, "Utilizador ou palavra-passe incorretos.", None

        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(rec, str):
            rec = {"password": hash_password(password), "created_at": now, "photo": "", "role": "user", "edition": "free"}
        elif "$" not in stored_hash:
            rec["password"] = hash_password(password)  # upgrade automático de hash antigo
        rec["last_login"] = now
        rec.setdefault("role", "user")
        rec.setdefault("edition", "free")
        users[real_name] = rec
        cls.save_users(users)
        cls.sync_rede_amx_profile(real_name, role=rec.get("role", "user"))

        access_tok = jwt_encode({"sub": real_name, "name": real_name, "auth": "local-free", "role": rec.get("role", "user"), "type": "access"}, ttl_hours=24)
        refresh_tok = jwt_encode({"sub": real_name, "auth": "local-free", "type": "refresh", "jti": str(uuid.uuid4())}, ttl_hours=168)

        if remember:
            _write_store(SESSION_FILE, {
                "token": access_tok,
                "refresh_token": refresh_tok,
                "username": real_name,
                "saved_at": now,
            })

        return True, "Login efetuado.", {
            "username": real_name,
            "record": rec,
            "access_token": access_tok,
            "refresh_token": refresh_tok,
        }

    @classmethod
    def remembered_session(cls):
        data = _read_store(SESSION_FILE, {})
        if not isinstance(data, dict):
            return None
        tok = data.get("token")
        if not tok:
            return None
        payload = jwt_decode(tok)
        if not payload:
            return None
        uname = data.get("username") or payload.get("sub")
        users = cls.load_users()
        if uname not in users:
            return None
        return {
            "username": uname,
            "access_token": tok,
            "refresh_token": data.get("refresh_token"),
            "payload": payload,
        }

    @staticmethod
    def logout():
        try:
            if _storage is not None and _storage.exists(os.path.basename(SESSION_FILE)):
                _storage.put(os.path.basename(SESSION_FILE), {})
        except Exception:
            pass
        try:
            if os.path.isfile(SESSION_FILE):
                os.remove(SESSION_FILE)
        except OSError:
            pass


# ── Janela Visual de Login & Registo (Estilo HUD AmX) ──────────────────────

def _style_btn(btn):
    btn.configure(
        bg=BTN_BG, fg=ACCENT, activebackground=ACCENT_DIM, activeforeground=ACCENT,
        relief="flat", bd=0, font=(FONT_MONO, 10, "bold"), cursor="hand2",
        highlightthickness=1, highlightbackground=ACCENT_DIM,
    )
    btn.bind("<Enter>", lambda _e: btn.configure(bg=BTN_HOVER, highlightbackground=ACCENT))
    btn.bind("<Leave>", lambda _e: btn.configure(bg=BTN_BG, highlightbackground=ACCENT_DIM))


class FreeLoginWindow(tk.Tk):
    """Janela de Acesso para a Edição Free (Registo + Login simples)."""

    def __init__(self, on_authenticated=None, on_vip_click=None):
        super().__init__()
        self.on_authenticated = on_authenticated
        self.on_vip_click = on_vip_click
        self.auth_result = None

        self.title("AmX Corporative Lda — Edição Free")
        self.geometry("480x640")
        self.resizable(False, False)
        self.configure(bg=BG)
        self._apply_icon()

        self.mode = "login"  # login | register
        self._build_ui()
        self.bind("<Return>", lambda _e: self._submit())

    def _apply_icon(self):
        ico = os.path.join(BASE_DIR, "amx.ico")
        if os.path.isfile(ico):
            try:
                self.iconbitmap(ico)
            except Exception:
                pass

    def _build_ui(self):
        c = tk.Canvas(self, width=480, height=640, bg=BG, highlightthickness=0)
        c.place(x=0, y=0)
        for x in range(0, 480, 28):
            c.create_line(x, 0, x, 640, fill="#0d1620")
        for y in range(0, 640, 28):
            c.create_line(0, y, 480, y, fill="#0d1620")
        c.create_text(240, 56, text="AmX", fill=ACCENT, font=(FONT_MONO, 28, "bold"))
        c.create_text(240, 86, text="▲ CORPORATIVE LDA · FREE EDITION ▲", fill=TEXT_DIM, font=(FONT_MONO, 9, "bold"))
        c.create_line(80, 108, 400, 108, fill=ACCENT_DIM)

        self.card = tk.Frame(self, bg=BG)
        self.card.place(x=65, y=126, width=350)

        # Alternador Entrar / Registar
        tabs = tk.Frame(self.card, bg=BG)
        tabs.pack(fill="x", pady=(0, 14))
        self.btn_tab_login = tk.Button(tabs, text="🔑  ENTRAR", command=lambda: self._switch_mode("login"))
        self.btn_tab_login.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 4))
        self.btn_tab_reg = tk.Button(tabs, text="✨  CRIAR CONTA", command=lambda: self._switch_mode("register"))
        self.btn_tab_reg.pack(side="left", fill="x", expand=True, ipady=6, padx=(4, 0))
        _style_btn(self.btn_tab_login)
        _style_btn(self.btn_tab_reg)

        tk.Label(self.card, text="NOME DE UTILIZADOR", bg=BG, fg=ACCENT, font=(FONT_MONO, 8, "bold")).pack(anchor="w")
        self.user_entry = tk.Entry(self.card, font=(FONT_MONO, 12), bg=PANEL_BG, fg=TEXT, insertbackground=ACCENT,
                                   relief="flat", highlightthickness=1, highlightbackground=ACCENT_DIM, highlightcolor=ACCENT)
        self.user_entry.pack(fill="x", pady=(2, 12), ipady=6)

        tk.Label(self.card, text="PALAVRA-PASSE", bg=BG, fg=ACCENT, font=(FONT_MONO, 8, "bold")).pack(anchor="w")
        self.pass_entry = tk.Entry(self.card, show="●", font=(FONT_MONO, 12), bg=PANEL_BG, fg=TEXT, insertbackground=ACCENT,
                                   relief="flat", highlightthickness=1, highlightbackground=ACCENT_DIM, highlightcolor=ACCENT)
        self.pass_entry.pack(fill="x", pady=(2, 8), ipady=6)
        self.pass_entry.bind("<KeyRelease>", lambda _e: self._update_strength())

        self.confirm_frame = tk.Frame(self.card, bg=BG)
        tk.Label(self.confirm_frame, text="CONFIRMAR PALAVRA-PASSE", bg=BG, fg=ACCENT, font=(FONT_MONO, 8, "bold")).pack(anchor="w")
        self.confirm_entry = tk.Entry(self.confirm_frame, show="●", font=(FONT_MONO, 12), bg=PANEL_BG, fg=TEXT, insertbackground=ACCENT,
                                      relief="flat", highlightthickness=1, highlightbackground=ACCENT_DIM, highlightcolor=ACCENT)
        self.confirm_entry.pack(fill="x", pady=(2, 6), ipady=6)
        self.strength_lbl = tk.Label(self.confirm_frame, text="Força: —", bg=BG, fg=TEXT_DIM, font=(FONT_MONO, 8))
        self.strength_lbl.pack(anchor="w", pady=(0, 6))

        self.remember_var = tk.BooleanVar(value=True)
        self.chk_remember = tk.Checkbutton(
            self.card, text="Manter sessão iniciada neste PC", variable=self.remember_var,
            bg=BG, fg=TEXT_DIM, selectcolor=PANEL_BG, activebackground=BG, activeforeground=ACCENT,
            font=(FONT_MONO, 8),
        )
        self.chk_remember.pack(anchor="w", pady=(4, 12))

        self.btn_submit = tk.Button(self.card, text="▶  ENTRAR NO SISTEMA", command=self._submit)
        self.btn_submit.pack(fill="x", ipady=9)
        _style_btn(self.btn_submit)

        if self.on_vip_click:
            b_vip = tk.Button(self.card, text="⭐  ENTRAR COM LICENÇA VIP (KEYAUTH)", command=self._go_vip)
            b_vip.pack(fill="x", pady=(10, 0), ipady=6)
            _style_btn(b_vip)
            b_vip.configure(font=(FONT_MONO, 8, "bold"), fg="#ffb700")

        self.status_lbl = tk.Label(self.card, text="", bg=BG, fg=TEXT_DIM, font=(FONT_MONO, 8), wraplength=340, justify="left")
        self.status_lbl.pack(anchor="w", pady=(12, 0))

        self._switch_mode("login" if FreeAuthService.load_users() else "register")
        self.user_entry.focus_set()

    def _switch_mode(self, mode: str):
        self.mode = mode
        if mode == "login":
            self.confirm_frame.pack_forget()
            self.chk_remember.pack(anchor="w", pady=(4, 12), before=self.btn_submit)
            self.btn_submit.configure(text="▶  ENTRAR NO SISTEMA")
            self.btn_tab_login.configure(bg=ACCENT_DIM)
            self.btn_tab_reg.configure(bg=BTN_BG)
            self.status_lbl.configure(text="Entra com o teu nome e palavra-passe.", fg=TEXT_DIM)
        else:
            self.confirm_frame.pack(fill="x", pady=(2, 4), before=self.chk_remember)
            self.btn_submit.configure(text="✨  REGISTAR E ENTRAR")
            self.btn_tab_reg.configure(bg=ACCENT_DIM)
            self.btn_tab_login.configure(bg=BTN_BG)
            self.status_lbl.configure(text="Registo rápido Free: cria apenas nome e palavra-passe.", fg="#00ff88")

    def _update_strength(self):
        if self.mode != "register":
            return
        pwd = self.pass_entry.get()
        if not pwd:
            self.strength_lbl.configure(text="Força: —", fg=TEXT_DIM)
            return
        score = sum([
            len(pwd) >= 6,
            len(pwd) >= 10,
            any(c.islower() for c in pwd),
            any(c.isupper() for c in pwd),
            any(c.isdigit() for c in pwd),
            any(not c.isalnum() for c in pwd),
        ])
        if score <= 2:
            self.strength_lbl.configure(text="Força: FRACA", fg=ERROR)
        elif score <= 4:
            self.strength_lbl.configure(text="Força: MÉDIA", fg="#ffb700")
        else:
            self.strength_lbl.configure(text="Força: FORTE", fg="#00ff88")

    def _submit(self):
        uname = self.user_entry.get().strip()
        pwd = self.pass_entry.get()
        if self.mode == "register":
            ok, msg, _rec = FreeAuthService.register(uname, pwd, self.confirm_entry.get())
            if not ok:
                self.status_lbl.configure(text=msg, fg=ERROR)
                return
        ok, msg, res = FreeAuthService.login(uname, pwd, remember=self.remember_var.get())
        if not ok:
            self.status_lbl.configure(text=msg, fg=ERROR)
            return

        self.auth_result = res
        self.status_lbl.configure(text=f"Bem-vindo, {res['username']}!", fg="#00ff88")
        self.update_idletasks()
        self.destroy()
        if self.on_authenticated:
            self.on_authenticated(res["username"], res["access_token"], res["refresh_token"])

    def _go_vip(self):
        self.destroy()
        if self.on_vip_click:
            self.on_vip_click()


# ── Arranque / Teste Standalone ────────────────────────────────────────────

def launch_free_auth(on_authenticated, on_vip_login=None):
    """Tenta auto-login pela sessão lembrada; se não existir, abre a janela Free."""
    sess = FreeAuthService.remembered_session()
    if sess:
        FreeAuthService.sync_rede_amx_profile(sess["username"])
        on_authenticated(sess["username"], sess["access_token"], sess.get("refresh_token"))
        return
    FreeLoginWindow(on_authenticated=on_authenticated, on_vip_click=on_vip_login).mainloop()


if __name__ == "__main__":
    def _demo_ok(username, access_tok, _refresh_tok):
        root = tk.Tk()
        root.title("AmX Free — Sessão Iniciada")
        root.geometry("460x260")
        root.configure(bg=BG)
        tk.Label(root, text=f"✅ SESSÃO INICIADA: @{username}", bg=BG, fg="#00ff88", font=(FONT_MONO, 13, "bold")).pack(pady=(35, 8))
        tk.Label(root, text="Guardado em users.json + rede_aires_users.json + JWT.", bg=BG, fg=TEXT_DIM, font=(FONT_MONO, 8)).pack()
        tk.Label(root, text=f"JWT: {access_tok[:36]}...", bg=BG, fg=ACCENT, font=(FONT_MONO, 8)).pack(pady=10)

        def sair():
            FreeAuthService.logout()
            root.destroy()
            launch_free_auth(_demo_ok)

        b = tk.Button(root, text="🚪 TERMINAR SESSÃO (LOGOUT)", command=sair)
        b.pack(pady=12, ipadx=10, ipady=6)
        _style_btn(b)
        root.mainloop()

    launch_free_auth(_demo_ok)