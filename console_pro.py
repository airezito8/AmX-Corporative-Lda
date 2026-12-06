#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
amx_console_pro.py — Módulo PS4 / PS5 Pro para AmX Corporative Lda
Inclui: Descoberta LAN, Explorador FTP interativo, Gestor de Savegames (Backup/Restauro/SFO)
e Monitor/Sniffer de Tráfego LAN filtrado pelo IP da consola.
"""

import csv
import datetime
import ftplib
import hashlib
import json
import os
import posixpath
import queue
import re
import shutil
import socket
import struct
import subprocess
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAVE_BACKUPS_DIR = os.path.join(BASE_DIR, "ps_save_backups")

BG = "#05080d"
PANEL_BG = "#0b0f16"
ACCENT = "#00e5ff"
ACCENT_DIM = "#0a2e36"
TEXT = "#d8f8ff"
TEXT_DIM = "#5e7a85"
ERROR = "#ff3b5c"
BTN_BG = "#0e1620"
FONT_MONO = "Consolas"

CONSOLE_PRESETS = {
    "PS4 GoldHEN": {"port": 2121, "user": "anonymous", "root": "/user/home", "save_root": "/user/home"},
    "PS5 etaHEN / ftpsrv": {"port": 2121, "user": "anonymous", "root": "/user/home", "save_root": "/user/home"},
    "PS4 / PS5 (/data)": {"port": 2121, "user": "anonymous", "root": "/data", "save_root": "/user/home"},
    "FTP Padrão (21)": {"port": 21, "user": "anonymous", "root": "/", "save_root": "/user/home"},
}


def style_btn(btn):
    btn.configure(
        bg=BTN_BG, fg=ACCENT, activebackground=ACCENT_DIM, activeforeground=ACCENT,
        relief="flat", bd=0, font=(FONT_MONO, 8, "bold"), cursor="hand2",
        highlightthickness=1, highlightbackground=ACCENT_DIM,
    )


def parse_param_sfo(data: bytes) -> dict:
    """Lê metadados padrão de ficheiros param.sfo (PS4/PS5) em modo só-leitura."""
    if not data or len(data) < 20 or data[:4] != b"\x00PSF":
        return {}
    try:
        _magic, _ver, key_tbl, data_tbl, entries = struct.unpack_from("<5I", data, 0)
        out = {}
        for i in range(min(entries, 256)):
            off = 20 + i * 16
            if off + 16 > len(data):
                break
            k_off, fmt, d_len, _d_max, d_off = struct.unpack_from("<HHIII", data, off)
            k_start = key_tbl + k_off
            k_end = data.find(b"\x00", k_start)
            if k_end == -1:
                continue
            key = data[k_start:k_end].decode("utf-8", errors="replace")
            v_start = data_tbl + d_off
            v_bytes = data[v_start:v_start + d_len]
            if fmt == 0x0204:
                out[key] = v_bytes.split(b"\x00", 1)[0].decode("utf-8", errors="replace")
            elif fmt == 0x0404 and len(v_bytes) >= 4:
                out[key] = struct.unpack_from("<I", v_bytes, 0)[0]
        return out
    except Exception:
        return {}


def get_local_subnet_prefix() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ".".join(ip.split(".")[:3]) + "."
    except Exception:
        return "192.168.1."


def discover_consoles_lan(ports=(2121, 21, 1337, 9020)) -> list:
    """Procura hosts na sub-rede local com portas FTP/Payload da PS4/PS5 abertas + SSDP."""
    found = {}
    prefix = get_local_subnet_prefix()

    # 1) SSDP multicast (PlayStation responde frequentemente no UPnP)
    try:
        msg = (
            "M-SEARCH * HTTP/1.1\r\n"
            "HOST: 239.255.255.250:1900\r\n"
            'MAN: "ssdp:discover"\r\n'
            "MX: 1\r\nST: ssdp:all\r\n\r\n"
        ).encode("ascii")
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        sock.settimeout(1.2)
        sock.sendto(msg, ("239.255.255.250", 1900))
        end_t = time.time() + 1.3
        while time.time() < end_t:
            try:
                raw, addr = sock.recvfrom(4096)
                txt = raw.decode("utf-8", errors="ignore")
                if any(k in txt.lower() for k in ("playstation", "ps4", "ps5", "sce")):
                    found.setdefault(addr[0], {"ip": addr[0], "ports": [], "tag": "SSDP PlayStation"})
            except socket.timeout:
                break
        sock.close()
    except Exception:
        pass

    # 2) Varredura rápida das portas típicas FTP/Payload na LAN
    lock = threading.Lock()

    def probe(ip):
        open_p = []
        for p in ports:
            try:
                with socket.create_connection((ip, p), timeout=0.22):
                    open_p.append(p)
            except OSError:
                pass
        if open_p:
            with lock:
                entry = found.setdefault(ip, {"ip": ip, "ports": [], "tag": "Host LAN"})
                entry["ports"] = sorted(set(entry["ports"]) | set(open_p))

    threads = []
    for i in range(1, 255):
        t = threading.Thread(target=probe, args=(f"{prefix}{i}",), daemon=True)
        threads.append(t)
        t.start()
    for t in threads:
        t.join(timeout=1.5)

    return sorted(found.values(), key=lambda x: x["ip"])


class ConsoleProWidget(tk.Frame):
    """Widget completo PS4 / PS5 Pro integrável em qualquer Page ou Tk root."""

    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        os.makedirs(SAVE_BACKUPS_DIR, exist_ok=True)

        self.ip_var = tk.StringVar(value="192.168.1.100")
        self.port_var = tk.StringVar(value="2121")
        self.user_var = tk.StringVar(value="anonymous")
        self.pass_var = tk.StringVar(value="")
        self.remote_path_var = tk.StringVar(value="/user/home")
        self.status_var = tk.StringVar(value="Pronto — configura o IP ou usa Descobrir na LAN.")
        self._busy = False
        self._sniffer_running = False
        self._sniffer_packets = []

        self._build_top_bar()

        style = ttk.Style()
        style.theme_use("default")
        style.configure("Console.TNotebook", background=BG, borderwidth=0)
        style.configure("Console.TNotebook.Tab", background=BTN_BG, foreground=TEXT_DIM, padding=[12, 6], font=(FONT_MONO, 8, "bold"))
        style.map("Console.TNotebook.Tab", background=[("selected", ACCENT_DIM)], foreground=[("selected", ACCENT)])

        nb = ttk.Notebook(self, style="Console.TNotebook")
        nb.pack(fill="both", expand=True, padx=14, pady=(4, 12))

        self.tab_ftp = tk.Frame(nb, bg=BG)
        self.tab_saves = tk.Frame(nb, bg=BG)
        self.tab_sniffer = tk.Frame(nb, bg=BG)

        nb.add(self.tab_ftp, text="  📂 LIGAÇÃO & EXPLORADOR FTP  ")
        nb.add(self.tab_saves, text="  💾 GESTOR DE SAVEGAMES  ")
        nb.add(self.tab_sniffer, text="  📡 SNIFFER & DIAGNÓSTICO LAN  ")

        self._build_ftp_tab()
        self._build_saves_tab()
        self._build_sniffer_tab()

    # ── Barra Superior Comum ───────────────────────────────────────────────

    def _build_top_bar(self):
        box = tk.Frame(self, bg=PANEL_BG, highlightthickness=1, highlightbackground=ACCENT_DIM)
        box.pack(fill="x", padx=14, pady=(10, 4), ipady=6)

        r1 = tk.Frame(box, bg=PANEL_BG)
        r1.pack(fill="x", padx=10, pady=4)
        for lbl, var, w, sec in [
            ("IP Consola:", self.ip_var, 16, False),
            ("Porta FTP:", self.port_var, 6, False),
            ("User:", self.user_var, 11, False),
            ("Pass:", self.pass_var, 10, True),
        ]:
            tk.Label(r1, text=lbl, bg=PANEL_BG, fg=TEXT, font=(FONT_MONO, 8)).pack(side="left", padx=(6, 2))
            tk.Entry(
                r1, textvariable=var, width=w, bg=BG, fg=TEXT, insertbackground=ACCENT,
                font=(FONT_MONO, 9), relief="flat", show="●" if sec else "",
                highlightthickness=1, highlightbackground=ACCENT_DIM,
            ).pack(side="left", padx=(0, 6), ipady=3)

        for txt, cmd in [
            ("🔍 DESCOBRIR LAN", self._discover_lan),
            ("🔌 TESTAR LIGAÇÃO", self._test_ftp),
        ]:
            b = tk.Button(r1, text=txt, command=cmd)
            b.pack(side="left", padx=4, ipady=3, ipadx=8)
            style_btn(b)

        r2 = tk.Frame(box, bg=PANEL_BG)
        r2.pack(fill="x", padx=10, pady=(2, 2))
        tk.Label(r2, text="Presets:", bg=PANEL_BG, fg=TEXT_DIM, font=(FONT_MONO, 8)).pack(side="left", padx=4)
        for name, cfg in CONSOLE_PRESETS.items():
            b = tk.Button(r2, text=name, command=lambda c=cfg, n=name: self._apply_preset(n, c))
            b.pack(side="left", padx=3, ipady=2, ipadx=6)
            style_btn(b)
            b.configure(font=(FONT_MONO, 7, "bold"))

        tk.Label(box, textvariable=self.status_var, bg=PANEL_BG, fg="#00ff88", font=(FONT_MONO, 8, "bold"), anchor="w").pack(fill="x", padx=14, pady=(4, 0))

    def _apply_preset(self, name, cfg):
        self.port_var.set(str(cfg["port"]))
        self.user_var.set(cfg["user"])
        self.remote_path_var.set(cfg["root"])
        self.status_var.set(f"Preset aplicado: {name}")

    def _ftp_connect(self, timeout=10.0) -> ftplib.FTP:
        host = self.ip_var.get().strip()
        port = int(self.port_var.get().strip() or "2121")
        user = self.user_var.get().strip() or "anonymous"
        pwd = self.pass_var.get()
        ftp = ftplib.FTP()
        ftp.connect(host, port, timeout=timeout)
        ftp.login(user, pwd)
        ftp.set_pasv(True)
        return ftp

    def _run_async(self, label, fn, on_ok):
        if self._busy:
            self.status_var.set("Operação em curso. Aguarda...")
            return
        self._busy = True
        self.status_var.set(f"A executar: {label}...")
        q = queue.Queue()

        def worker():
            try:
                q.put(("ok", fn()))
            except Exception as exc:
                q.put(("err", exc))

        def poll():
            try:
                st, val = q.get_nowait()
            except queue.Empty:
                if self.winfo_exists():
                    self.after(100, poll)
                return
            self._busy = False
            if st == "ok":
                self.status_var.set(f"Concluído: {label}")
                on_ok(val)
            else:
                self.status_var.set(f"Erro ({label}): {val}")
                messagebox.showerror("Consola PS4/PS5", f"{label}:\n{val}", parent=self)

        threading.Thread(target=worker, daemon=True).start()
        self.after(100, poll)

    def _discover_lan(self):
        def work():
            return discover_consoles_lan()

        def done(hosts):
            if not hosts:
                messagebox.showinfo("Descoberta LAN", "Nenhuma consola encontrada com portas FTP/SSDP abertas.", parent=self)
                return
            win = tk.Toplevel(self)
            win.title("Consolas Detetadas na LAN")
            win.geometry("480x280")
            win.configure(bg=BG)
            lb = tk.Listbox(win, bg=PANEL_BG, fg=TEXT, font=(FONT_MONO, 9), relief="flat")
            lb.pack(fill="both", expand=True, padx=12, pady=12)
            for h in hosts:
                lb.insert("end", f"{h['ip']}  |  {h['tag']}  |  portas: {h['ports']}")

            def pick(_e=None):
                sel = lb.curselection()
                if not sel:
                    return
                h = hosts[sel[0]]
                self.ip_var.set(h["ip"])
                if 2121 in h["ports"]:
                    self.port_var.set("2121")
                elif 21 in h["ports"]:
                    self.port_var.set("21")
                win.destroy()

            lb.bind("<Double-Button-1>", pick)
            b = tk.Button(win, text="SELECIONAR IP", command=pick)
            b.pack(fill="x", padx=12, pady=(0, 12), ipady=5)
            style_btn(b)

        self._run_async("procurar consolas na LAN", work, done)

    def _test_ftp(self):
        def work():
            ftp = self._ftp_connect(timeout=5.0)
            welcome = ftp.getwelcome()
            pwd = ftp.pwd()
            ftp.quit()
            return welcome, pwd

        self._run_async("testar ligação FTP", work, lambda res: messagebox.showinfo("Ligação OK", f"Banner: {res[0]}\nDiretoria: {res[1]}", parent=self))

    # ── ABA 1: Explorador FTP Interativo ───────────────────────────────────

    def _build_ftp_tab(self):
        bar = tk.Frame(self.tab_ftp, bg=BG)
        bar.pack(fill="x", padx=8, pady=6)
        tk.Label(bar, text="Pasta Remota:", bg=BG, fg=TEXT_DIM, font=(FONT_MONO, 8)).pack(side="left")
        e = tk.Entry(bar, textvariable=self.remote_path_var, bg=PANEL_BG, fg=TEXT, font=(FONT_MONO, 9), relief="flat", highlightthickness=1, highlightbackground=ACCENT_DIM)
        e.pack(side="left", fill="x", expand=True, padx=6, ipady=4)
        e.bind("<Return>", lambda _e: self._ftp_list())

        for txt, cmd in [
            ("⬆ SUBIR", self._ftp_up),
            ("📂 LISTAR", self._ftp_list),
            ("⬇ DOWNLOAD", self._ftp_download_sel),
            ("⬆ UPLOAD", self._ftp_upload),
            ("📁 NOVA PASTA", self._ftp_mkdir),
            ("🗑 APAGAR", self._ftp_delete),
        ]:
            b = tk.Button(bar, text=txt, command=cmd)
            b.pack(side="left", padx=2, ipady=4, ipadx=6)
            style_btn(b)
            b.configure(font=(FONT_MONO, 7, "bold"))

        wrap = tk.Frame(self.tab_ftp, bg=PANEL_BG, highlightthickness=1, highlightbackground=ACCENT_DIM)
        wrap.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        sb = ttk.Scrollbar(wrap, orient="vertical")
        self.ftp_tree = ttk.Treeview(wrap, columns=("tipo", "nome", "tamanho"), show="headings", yscrollcommand=sb.set)
        sb.configure(command=self.ftp_tree.yview)
        for c, w in (("tipo", 80), ("nome", 500), ("tamanho", 140)):
            self.ftp_tree.heading(c, text=c.upper())
            self.ftp_tree.column(c, width=w, anchor="e" if c == "tamanho" else "w")
        self.ftp_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.ftp_tree.bind("<Double-Button-1>", self._ftp_double_click)

    def _ftp_list_entries(self, ftp, path: str) -> list:
        ftp.cwd(path)
        entries = []
        try:
            for name, facts in ftp.mlsd():
                if name in (".", ".."):
                    continue
                is_dir = facts.get("type") == "dir"
                size = int(facts.get("size") or 0) if not is_dir else 0
                entries.append({"name": name, "type": "dir" if is_dir else "file", "size": size})
        except Exception:
            lines = []
            ftp.retrlines("LIST", lines.append)
            for ln in lines:
                parts = ln.split(None, 8)
                if len(parts) < 9:
                    continue
                name = parts[8].strip()
                if name in (".", ".."):
                    continue
                is_dir = parts[0].startswith("d")
                try:
                    size = int(parts[4]) if not is_dir else 0
                except ValueError:
                    size = 0
                entries.append({"name": name, "type": "dir" if is_dir else "file", "size": size})
        entries.sort(key=lambda x: (x["type"] != "dir", x["name"].lower()))
        return entries

    def _ftp_list(self):
        path = self.remote_path_var.get().strip() or "/"

        def work():
            ftp = self._ftp_connect()
            try:
                return self._ftp_list_entries(ftp, path)
            finally:
                ftp.quit()

        def done(entries):
            self.ftp_tree.delete(*self.ftp_tree.get_children())
            for it in entries:
                tipo = "📁 DIR" if it["type"] == "dir" else "📄 FILE"
                sz = "—" if it["type"] == "dir" else f"{it['size']:,} B"
                self.ftp_tree.insert("", "end", values=(tipo, it["name"], sz))

        self._run_async(f"listar {path}", work, done)

    def _ftp_up(self):
        cur = self.remote_path_var.get().strip() or "/"
        parent = posixpath.dirname(cur.rstrip("/")) or "/"
        self.remote_path_var.set(parent)
        self._ftp_list()

    def _ftp_double_click(self, _e=None):
        sel = self.ftp_tree.selection()
        if not sel:
            return
        tipo, name, _sz = self.ftp_tree.item(sel[0], "values")
        if "DIR" in tipo:
            cur = self.remote_path_var.get().strip() or "/"
            self.remote_path_var.set(posixpath.join(cur, name))
            self._ftp_list()
        else:
            self._ftp_download_sel()

    def _ftp_download_sel(self):
        sel = self.ftp_tree.selection()
        if not sel:
            return
        tipo, name, _sz = self.ftp_tree.item(sel[0], "values")
        if "DIR" in tipo:
            messagebox.showinfo("Download", "Para transferir pastas inteiras de saves, usa a aba 'Gestor de Savegames'.", parent=self)
            return
        remote = posixpath.join(self.remote_path_var.get().strip() or "/", name)
        local = filedialog.asksaveasfilename(initialfile=name, parent=self)
        if not local:
            return

        def work():
            ftp = self._ftp_connect(timeout=20)
            try:
                with open(local, "wb") as f:
                    ftp.retrbinary(f"RETR {remote}", f.write)
                return os.path.getsize(local)
            finally:
                ftp.quit()

        self._run_async(f"download {name}", work, lambda b: messagebox.showinfo("FTP", f"Descarregado ({b:,} bytes):\n{local}", parent=self))

    def _ftp_upload(self):
        local = filedialog.askopenfilename(parent=self)
        if not local:
            return
        remote = posixpath.join(self.remote_path_var.get().strip() or "/", os.path.basename(local))

        def work():
            ftp = self._ftp_connect(timeout=20)
            try:
                with open(local, "rb") as f:
                    ftp.storbinary(f"STOR {remote}", f)
                return remote
            finally:
                ftp.quit()

        self._run_async(f"upload {os.path.basename(local)}", work, lambda _r: self._ftp_list())

    def _ftp_mkdir(self):
        name = simpledialog.askstring("Nova Pasta", "Nome da pasta:", parent=self)
        if not name:
            return
        target = posixpath.join(self.remote_path_var.get().strip() or "/", name.strip())

        def work():
            ftp = self._ftp_connect()
            try:
                ftp.mkd(target)
            finally:
                ftp.quit()

        self._run_async("criar pasta", work, lambda _r: self._ftp_list())

    def _ftp_delete(self):
        sel = self.ftp_tree.selection()
        if not sel:
            return
        tipo, name, _sz = self.ftp_tree.item(sel[0], "values")
        target = posixpath.join(self.remote_path_var.get().strip() or "/", name)
        if not messagebox.askyesno("Confirmar", f"Apagar remotamente?\n{target}", parent=self):
            return

        def work():
            ftp = self._ftp_connect()
            try:
                if "DIR" in tipo:
                    ftp.rmd(target)
                else:
                    ftp.delete(target)
            finally:
                ftp.quit()

        self._run_async(f"apagar {name}", work, lambda _r: self._ftp_list())

    # ── ABA 2: Gestor Completo de Savegames (Backup / SFO / Restauro) ──────

    def _build_saves_tab(self):
        top = tk.Frame(self.tab_saves, bg=BG)
        top.pack(fill="x", padx=8, pady=6)
        tk.Label(top, text="User ID na Consola:", bg=BG, fg=TEXT_DIM, font=(FONT_MONO, 8)).pack(side="left")
        self.save_user_var = tk.StringVar(value="")
        self.save_user_combo = ttk.Combobox(top, textvariable=self.save_user_var, width=16)
        self.save_user_combo.pack(side="left", padx=6)

        for txt, cmd in [
            ("👤 DETETAR PERFIS", self._scan_save_users),
            ("📋 LISTAR SAVES CONSOLA", self._list_remote_saves),
            ("⬇ BACKUP SAVE (SHA-256)", self._backup_selected_save),
            ("⬆ RESTAURAR BACKUP", self._restore_local_backup),
            ("🔍 LER PARAM.SFO LOCAL", self._inspect_local_sfo),
            ("📂 PASTA BACKUPS", self._open_backups_dir),
        ]:
            b = tk.Button(top, text=txt, command=cmd)
            b.pack(side="left", padx=2, ipady=4, ipadx=6)
            style_btn(b)
            b.configure(font=(FONT_MONO, 7, "bold"))

        split = tk.PanedWindow(self.tab_saves, orient="horizontal", bg=BG, sashwidth=6)
        split.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        left = tk.Frame(split, bg=PANEL_BG, highlightthickness=1, highlightbackground=ACCENT_DIM)
        split.add(left, stretch="always")
        tk.Label(left, text="SAVES NA CONSOLA (/user/home/<id>/savedata)", bg=PANEL_BG, fg=ACCENT, font=(FONT_MONO, 8, "bold")).pack(anchor="w", padx=8, pady=4)
        self.remote_saves_lb = tk.Listbox(left, bg=BG, fg=TEXT, font=(FONT_MONO, 9), relief="flat", selectbackground=ACCENT_DIM)
        self.remote_saves_lb.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        right = tk.Frame(split, bg=PANEL_BG, highlightthickness=1, highlightbackground=ACCENT_DIM)
        split.add(right, stretch="always")
        tk.Label(right, text="BACKUPS LOCAIS & METADADOS PARAM.SFO", bg=PANEL_BG, fg="#00ff88", font=(FONT_MONO, 8, "bold")).pack(anchor="w", padx=8, pady=4)
        self.local_saves_lb = tk.Listbox(right, bg=BG, fg=TEXT, font=(FONT_MONO, 8), relief="flat", selectbackground=ACCENT_DIM, height=10)
        self.local_saves_lb.pack(fill="x", padx=8, pady=(0, 6))
        self.local_saves_lb.bind("<<ListboxSelect>>", self._on_select_local_backup)

        self.save_info_box = scrolledtext.ScrolledText(right, bg=BG, fg=TEXT, font=(FONT_MONO, 8), relief="flat")
        self.save_info_box.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self._refresh_local_backups()

    def _scan_save_users(self):
        def work():
            ftp = self._ftp_connect()
            try:
                entries = self._ftp_list_entries(ftp, "/user/home")
                return [e["name"] for e in entries if e["type"] == "dir"]
            finally:
                ftp.quit()

        def done(users):
            self.save_user_combo["values"] = users
            if users:
                self.save_user_var.set(users[0])
                self._list_remote_saves()
            else:
                messagebox.showinfo("Perfis", "Nenhum perfil encontrado em /user/home.", parent=self)

        self._run_async("detetar perfis em /user/home", work, done)

    def _remote_save_base(self) -> str:
        uid = self.save_user_var.get().strip()
        return f"/user/home/{uid}/savedata" if uid else "/user/home"

    def _list_remote_saves(self):
        base = self._remote_save_base()

        def work():
            ftp = self._ftp_connect()
            try:
                return self._ftp_list_entries(ftp, base)
            finally:
                ftp.quit()

        def done(entries):
            self.remote_saves_lb.delete(0, "end")
            for e in entries:
                if e["type"] == "dir":
                    self.remote_saves_lb.insert("end", e["name"])

        self._run_async(f"listar saves em {base}", work, done)

    def _ftp_download_tree(self, ftp, remote_dir: str, local_dir: str, manifest_files: list):
        os.makedirs(local_dir, exist_ok=True)
        for item in self._ftp_list_entries(ftp, remote_dir):
            r_path = posixpath.join(remote_dir, item["name"])
            l_path = os.path.join(local_dir, item["name"])
            if item["type"] == "dir":
                self._ftp_download_tree(ftp, r_path, l_path, manifest_files)
            else:
                sha = hashlib.sha256()
                with open(l_path, "wb") as f:
                    def _write(chunk):
                        sha.update(chunk)
                        f.write(chunk)
                    ftp.retrbinary(f"RETR {r_path}", _write)
                manifest_files.append({
                    "rel_path": os.path.relpath(l_path, local_dir),
                    "remote_path": r_path,
                    "size": os.path.getsize(l_path),
                    "sha256": sha.hexdigest(),
                })

    def _backup_selected_save(self):
        sel = self.remote_saves_lb.curselection()
        if not sel:
            messagebox.showwarning("Backup", "Seleciona um Title ID na lista da consola.", parent=self)
            return
        title_id = self.remote_saves_lb.get(sel[0])
        uid = self.save_user_var.get().strip() or "default"
        remote_dir = posixpath.join(self._remote_save_base(), title_id)
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        dest_dir = os.path.join(SAVE_BACKUPS_DIR, f"{uid}_{title_id}_{stamp}")

        def work():
            ftp = self._ftp_connect(timeout=20)
            files = []
            try:
                self._ftp_download_tree(ftp, remote_dir, dest_dir, files)
            finally:
                ftp.quit()
            # Tentar extrair metadados se houver param.sfo não cifrado
            sfo_meta = {}
            for root, _d, fnames in os.walk(dest_dir):
                for fn in fnames:
                    if fn.lower() == "param.sfo":
                        with open(os.path.join(root, fn), "rb") as sf:
                            sfo_meta = parse_param_sfo(sf.read())
                        break
            manifest = {
                "title_id": title_id,
                "user_id": uid,
                "console_ip": self.ip_var.get().strip(),
                "remote_dir": remote_dir,
                "backed_up_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "sfo_meta": sfo_meta,
                "files": files,
            }
            with open(os.path.join(dest_dir, "save_manifest.json"), "w", encoding="utf-8") as mf:
                json.dump(manifest, mf, indent=2, ensure_ascii=False)
            return dest_dir, len(files)

        def done(res):
            self._refresh_local_backups()
            messagebox.showinfo("Backup Concluído", f"{res[1]} ficheiro(s) guardados com SHA-256 em:\n{res[0]}", parent=self)

        self._run_async(f"backup save {title_id}", work, done)

    def _refresh_local_backups(self):
        self.local_saves_lb.delete(0, "end")
        self._local_backup_dirs = []
        if not os.path.isdir(SAVE_BACKUPS_DIR):
            return
        for name in sorted(os.listdir(SAVE_BACKUPS_DIR), reverse=True):
            full = os.path.join(SAVE_BACKUPS_DIR, name)
            if os.path.isdir(full):
                self._local_backup_dirs.append(full)
                self.local_saves_lb.insert("end", name)

    def _on_select_local_backup(self, _e=None):
        sel = self.local_saves_lb.curselection()
        if not sel:
            return
        folder = self._local_backup_dirs[sel[0]]
        mpath = os.path.join(folder, "save_manifest.json")
        self.save_info_box.delete("1.0", "end")
        if os.path.isfile(mpath):
            with open(mpath, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.save_info_box.insert("1.0", json.dumps(data, indent=2, ensure_ascii=False))
        else:
            self.save_info_box.insert("1.0", f"Pasta: {folder}\n(sem save_manifest.json)")

    def _restore_local_backup(self):
        sel = self.local_saves_lb.curselection()
        if not sel:
            messagebox.showwarning("Restauro", "Seleciona um backup local à direita.", parent=self)
            return
        folder = self._local_backup_dirs[sel[0]]
        mpath = os.path.join(folder, "save_manifest.json")
        default_remote = self.remote_path_var.get().strip()
        if os.path.isfile(mpath):
            with open(mpath, "r", encoding="utf-8") as f:
                default_remote = json.load(f).get("remote_dir") or default_remote
        target = simpledialog.askstring("Restaurar para a Consola", "Pasta remota destino na consola:", initialvalue=default_remote, parent=self)
        if not target:
            return
        if not messagebox.askyesno("Confirmar Restauro", f"Enviar todos os ficheiros de:\n{folder}\npara:\n{target}?", parent=self):
            return

        def _ensure_remote_dir(ftp, rdir):
            parts = [p for p in rdir.split("/") if p]
            cur = ""
            for p in parts:
                cur += "/" + p
                try:
                    ftp.cwd(cur)
                except ftplib.error_perm:
                    ftp.mkd(cur)

        def work():
            ftp = self._ftp_connect(timeout=20)
            sent = 0
            try:
                _ensure_remote_dir(ftp, target)
                for root, _d, fnames in os.walk(folder):
                    for fn in fnames:
                        if fn == "save_manifest.json":
                            continue
                        l_file = os.path.join(root, fn)
                        rel = os.path.relpath(l_file, folder).replace("\\", "/")
                        r_file = posixpath.join(target, rel)
                        _ensure_remote_dir(ftp, posixpath.dirname(r_file))
                        with open(l_file, "rb") as f:
                            ftp.storbinary(f"STOR {r_file}", f)
                        sent += 1
            finally:
                ftp.quit()
            return sent

        self._run_async("restaurar backup", work, lambda n: messagebox.showinfo("Restauro", f"{n} ficheiro(s) enviados para {target}.", parent=self))

    def _inspect_local_sfo(self):
        p = filedialog.askopenfilename(title="Selecionar param.sfo", filetypes=[("SFO", "*.sfo"), ("Todos", "*.*")], parent=self)
        if not p:
            return
        with open(p, "rb") as f:
            meta = parse_param_sfo(f.read())
        self.save_info_box.delete("1.0", "end")
        self.save_info_box.insert("1.0", json.dumps(meta, indent=2, ensure_ascii=False) if meta else "Ficheiro não é um param.sfo válido (ou está cifrado).")

    def _open_backups_dir(self):
        try:
            if os.name == "nt":
                os.startfile(SAVE_BACKUPS_DIR)
            else:
                subprocess.Popen(["xdg-open", SAVE_BACKUPS_DIR])
        except Exception as exc:
            messagebox.showerror("Erro", str(exc), parent=self)

    # ── ABA 3: Sniffer & Diagnóstico de Rede da Consola ────────────────────

    def _build_sniffer_tab(self):
        top = tk.Frame(self.tab_sniffer, bg=BG)
        top.pack(fill="x", padx=8, pady=6)
        tk.Label(top, text="Monitor passivo de ligações e pacotes filtrados pelo IP da consola na tua LAN.", bg=BG, fg=TEXT_DIM, font=(FONT_MONO, 8)).pack(side="left")

        btns = tk.Frame(self.tab_sniffer, bg=BG)
        btns.pack(fill="x", padx=8, pady=4)
        for txt, cmd in [
            ("🩺 SCAN PORTAS CONSOLA", self._scan_console_ports),
            ("▶ INICIAR MONITOR / SNIFFER", self._start_sniffer),
            ("■ PARAR", self._stop_sniffer),
            ("🧹 LIMPAR", lambda: (self._sniffer_packets.clear(), self.sniff_tree.delete(*self.sniff_tree.get_children()))),
            ("💾 EXPORTAR CSV", self._export_sniffer_csv),
        ]:
            b = tk.Button(btns, text=txt, command=cmd)
            b.pack(side="left", padx=3, ipady=4, ipadx=8)
            style_btn(b)
            b.configure(font=(FONT_MONO, 7, "bold"))

        wrap = tk.Frame(self.tab_sniffer, bg=PANEL_BG, highlightthickness=1, highlightbackground=ACCENT_DIM)
        wrap.pack(fill="both", expand=True, padx=8, pady=(4, 8))
        sb = ttk.Scrollbar(wrap, orient="vertical")
        cols = ("hora", "proto", "origem", "destino", "tam", "info")
        self.sniff_tree = ttk.Treeview(wrap, columns=cols, show="headings", yscrollcommand=sb.set)
        sb.configure(command=self.sniff_tree.yview)
        for c, w in (("hora", 80), ("proto", 70), ("origem", 160), ("destino", 160), ("tam", 70), ("info", 320)):
            self.sniff_tree.heading(c, text=c.upper())
            self.sniff_tree.column(c, width=w, anchor="w")
        self.sniff_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

    def _add_sniff_row(self, proto, src, dst, size, info):
        row = (datetime.datetime.now().strftime("%H:%M:%S"), proto, src, dst, size, info[:140])
        self._sniffer_packets.append(row)
        if len(self._sniffer_packets) > 1500:
            self._sniffer_packets = self._sniffer_packets[-1000:]
        try:
            self.sniff_tree.insert("", "end", values=row)
            self.sniff_tree.yview_moveto(1.0)
        except Exception:
            pass

    def _scan_console_ports(self):
        ip = self.ip_var.get().strip()
        ports = {21: "FTP", 2121: "GoldHEN/etaHEN FTP", 1337: "FTP Alt", 9020: "BinLoader", 9021: "GoldHEN BinLoader", 9090: "Payload Server", 80: "HTTP", 443: "HTTPS", 9295: "Remote Play", 9296: "Remote Play", 9297: "Remote Play"}

        def work():
            res = []
            for p, desc in ports.items():
                try:
                    t0 = time.time()
                    with socket.create_connection((ip, p), timeout=0.6):
                        ms = int((time.time() - t0) * 1000)
                        res.append((p, desc, f"ABERTA ({ms}ms)"))
                except OSError:
                    res.append((p, desc, "fechada"))
            return res

        def done(res):
            for p, desc, st in res:
                if "ABERTA" in st:
                    self._add_sniff_row("PORT", ip, f"{ip}:{p}", 0, f"{desc} -> {st}")

        self._run_async(f"scan portas {ip}", work, done)

    def _start_sniffer(self):
        if self._sniffer_running:
            return
        target_ip = self.ip_var.get().strip()
        self._sniffer_running = True
        self.status_var.set(f"Monitor ativo para {target_ip}...")

        def worker():
            # Tenta captura bruta com scapy filtrada apenas ao IP da consola; senão monitoriza netstat/psutil
            try:
                from scapy.all import sniff, IP, TCP, UDP
                def on_pkt(pkt):
                    if pkt.haslayer(IP):
                        src = pkt[IP].src
                        dst = pkt[IP].dst
                        if target_ip not in (src, dst):
                            return
                        proto = "TCP" if pkt.haslayer(TCP) else ("UDP" if pkt.haslayer(UDP) else "IP")
                        s_p = pkt[TCP].sport if pkt.haslayer(TCP) else (pkt[UDP].sport if pkt.haslayer(UDP) else "")
                        d_p = pkt[TCP].dport if pkt.haslayer(TCP) else (pkt[UDP].dport if pkt.haslayer(UDP) else "")
                        info = pkt.summary()[:120]
                        self.after(0, lambda: self._add_sniff_row(proto, f"{src}:{s_p}", f"{dst}:{d_p}", len(pkt), info))

                sniff(filter=f"host {target_ip}", prn=on_pkt, store=False, stop_filter=lambda _x: not self._sniffer_running)
                return
            except Exception:
                pass

            # Fallback sem admin: monitorizar conexões ativas no sistema para target_ip
            seen = set()
            while self._sniffer_running:
                try:
                    out = subprocess.check_output(["netstat", "-an"], text=True, errors="ignore", timeout=5)
                    for ln in out.splitlines():
                        if target_ip in ln:
                            parts = ln.split()
                            sig = " ".join(parts[:4])
                            if sig not in seen:
                                seen.add(sig)
                                proto = parts[0] if parts else "TCP"
                                laddr = parts[1] if len(parts) > 1 else ""
                                raddr = parts[2] if len(parts) > 2 else ""
                                state = parts[3] if len(parts) > 3 else ""
                                self.after(0, lambda p=proto, l=laddr, r=raddr, s=state: self._add_sniff_row(p, l, r, 0, f"Estado: {s}"))
                except Exception:
                    pass
                time.sleep(1.5)

        threading.Thread(target=worker, daemon=True).start()

    def _stop_sniffer(self):
        self._sniffer_running = False
        self.status_var.set("Monitor parado.")

    def _export_sniffer_csv(self):
        if not self._sniffer_packets:
            return
        p = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")], initialfile="console_sniffer.csv", parent=self)
        if not p:
            return
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Hora", "Protocolo", "Origem", "Destino", "Tamanho", "Info"])
            w.writerows(self._sniffer_packets)
        messagebox.showinfo("Exportado", p, parent=self)


if __name__ == "__main__":
    root = tk.Tk()
    root.title("AmX // PS4 & PS5 Pro")
    root.geometry("1080x720")
    root.configure(bg=BG)
    w = ConsoleProWidget(root)
    w.pack(fill="both", expand=True)
    root.mainloop()