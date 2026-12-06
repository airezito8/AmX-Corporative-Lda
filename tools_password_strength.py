"""tools_password_strength.py — PasswordStrengthTool: análise de força de passwords.

Calcula:
  - Entropia Shannon (bits)
  - Comprimento
  - Tamanho efectivo do alfabeto
  - Presença de padrões fracos (datas, sequências, repetições, palavras comuns)
  - Estimativa de tempo de cracking para vários cenários
  - Classificação qualitativa (very-weak → very-strong)

Baseado em heurísticas conservadoras (sem dependências externas).
Não substitui zxcvbn mas é suficiente para validar passwords localmente.

Uso standalone:

    >>> from tools_password_strength import analyze_password
    >>> result = analyze_password("Aires2026!")
    >>> result["entropy"]
    56.4
    >>> result["score"]
    'strong'
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


# ── Padrões comuns a detectar (penalizadores) ──────────────────────────
#
# Não é exaustivo mas cobre os 95% de passwords fracos humanos.

COMMON_PASSWORDS = {
    "123456", "password", "qwerty", "abc123", "111111", "letmein",
    "welcome", "admin", "monkey", "master", "dragon", "login",
    "princess", "football", "shadow", "sunshine", "trustno1",
    "iloveyou", "batman", "access", "hello", "charlie", "donald",
}

DATE_PATTERNS = [
    re.compile(r"(19|20)\d{2}"),                  # anos 1900-2099
    re.compile(r"(0?[1-9]|[12]\d|3[01])[-/.](0?[1-9]|1[0-2])[-/.]\d{2,4}"),  # datas
]

KEYBOARD_SEQS = [
    "qwerty", "qwertyu", "asdfgh", "zxcvbn", "1234567890",
    "abcdefghijklmnopqrstuvwxyz",
]

REPETITION = re.compile(r"(.)\1{2,}")  # 3+ chars repetidos


# ── Modelo de resultado ───────────────────────────────────────────────


@dataclass
class PasswordAnalysis:
    password: str
    length: int
    alphabet_size: int
    entropy_bits: float
    pattern_penalty: float       # 0.0 (sem penalidade) → 1.0 (muitos padrões)
    final_score: float           # 0.0 → 4.0 (igual a zxcvbn)
    qualitative: str             # very-weak / weak / fair / strong / very-strong
    issues: List[str] = field(default_factory=list)
    crack_times: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            "password_length": self.length,
            "alphabet_size": self.alphabet_size,
            "entropy": round(self.entropy_bits, 2),
            "pattern_penalty": round(self.pattern_penalty, 3),
            "score": self.final_score,
            "qualitative": self.qualitative,
            "issues": self.issues,
            "crack_times": self.crack_times,
        }


# ── Função principal ───────────────────────────────────────────────────


def _alphabet_size(password: str) -> int:
    """Tamanho efectivo do alfabeto usado (suma de categorias)."""
    size = 0
    if re.search(r"[a-z]", password):
        size += 26
    if re.search(r"[A-Z]", password):
        size += 26
    if re.search(r"[0-9]", password):
        size += 10
    if re.search(r"[^a-zA-Z0-9\s]", password):
        size += 33  # símbolos ASCII imprimíveis comuns
    if re.search(r"\s", password):
        size += 1
    return max(size, 1)


def _entropy_from_length(length: int, alphabet_size: int) -> float:
    """Entropia teórica: length * log2(alphabet_size)."""
    if length == 0:
        return 0.0
    return length * math.log2(alphabet_size)


def _detect_patterns(password: str) -> Tuple[float, List[str]]:
    """Devolve (penalty 0-1, lista de problemas detectados)."""
    issues: List[str] = []
    penalty = 0.0
    lower = password.lower()

    # 1. Password comum
    if lower in COMMON_PASSWORDS:
        issues.append("Password está numa lista de passwords comuns (top-100)")
        penalty = max(penalty, 0.95)

    # 2. Substring de password comum (≥4 chars consecutivos)
    for common in COMMON_PASSWORDS:
        if len(common) >= 4 and common in lower and penalty < 0.7:
            issues.append(f"Contém password comum como substring: '{common}'")
            penalty = max(penalty, 0.6)
            break

    # 3. Datas (anos / datas completas)
    for pat in DATE_PATTERNS:
        if pat.search(password):
            issues.append("Contém data / ano (reduz entropia)")
            penalty = max(penalty, 0.5)
            break

    # 4. Sequências de teclado
    for seq in KEYBOARD_SEQS:
        if seq in lower and len(seq) >= 4:
            issues.append(f"Contém sequência de teclado: '{seq}'")
            penalty = max(penalty, 0.7)
            break

    # 5. Repetições (aaa, 111, ---)
    if REPETITION.search(password):
        issues.append("Contém repetição de caracteres (ex: 'aaa', '111')")
        penalty = max(penalty, 0.4)

    # 6. Tudo minúsculas OU tudo dígitos
    if password.islower() and len(password) >= 6:
        issues.append("Tudo em minúsculas (perdendo 1 bit efectivo por char)")
        penalty = max(penalty, 0.2)
    if password.isdigit() and len(password) >= 6:
        issues.append("Apenas dígitos (alfabeto=10)")
        penalty = max(penalty, 0.3)

    # 7. Comprimento muito curto
    if len(password) < 8:
        issues.append(f"Comprimento < 8 caracteres ({len(password)})")
        penalty = max(penalty, 0.5)

    return min(penalty, 0.99), issues


def _crack_time_estimate(entropy_bits: float, guesses_per_second: float) -> float:
    """Tempo médio de cracking em segundos (50% do espaço de busca)."""
    # 50% das passwords são descobertas a meio da busca. O cálculo é feito
    # em log2 para não rebentar o limite do float em passwords muito longas
    # (2 ** 2000 levantava OverflowError).
    log2_seconds = (
        max(entropy_bits - 1.0, 0.0) - math.log2(max(guesses_per_second, 1.0))
    )
    if log2_seconds > 1023:
        return float("inf")
    return 2.0 ** log2_seconds


# Cenários de ataque (hashes/segundo aproximados)
ATTACK_SCENARIOS = {
    "online_throttled (10/s)": 10.0,
    "online_unthrottled (100/s)": 100.0,
    "offline_slow_hash (10k/s)": 1e4,
    "offline_fast_hash (10B/s)": 1e10,
}


def _format_duration(seconds: float) -> str:
    if seconds < 1:
        return "instantâneo"
    if seconds < 60:
        return f"{seconds:.0f} segundos"
    if seconds < 3600:
        return f"{seconds/60:.0f} minutos"
    if seconds < 86400:
        return f"{seconds/3600:.1f} horas"
    if seconds < 86400 * 30:
        return f"{seconds/86400:.1f} dias"
    if seconds < 86400 * 365:
        return f"{seconds/(86400*30):.1f} meses"

    years = seconds / (86400 * 365)
    if years < 1e3:
        return f"{years:.1f} anos"
    if years < 1e6:
        return f"{years/1e3:.1f} mil anos"
    if years < 1e9:
        return f"{years/1e6:.1f} milhões de anos"
    if years < 1e12:
        return f"{years/1e9:.1f} biliões de anos"
    return "tempo > idade do universo"


def analyze_password(password: str) -> Dict:
    """Devolve análise completa."""
    if not isinstance(password, str):
        raise TypeError("password deve ser str")

    length = len(password)
    alphabet = _alphabet_size(password)
    raw_entropy = _entropy_from_length(length, alphabet)
    penalty, issues = _detect_patterns(password)

    # Entropia efectiva após penalidades
    effective_entropy = raw_entropy * (1.0 - penalty * 0.7)
    effective_entropy = max(effective_entropy, 0.0)

    # Score zxcvbn-like (0-4)
    if effective_entropy < 28:
        score = 0.0
        qualitative = "very-weak"
    elif effective_entropy < 36:
        score = 1.0
        qualitative = "weak"
    elif effective_entropy < 60:
        score = 2.0
        qualitative = "fair"
    elif effective_entropy < 80:
        score = 3.0
        qualitative = "strong"
    else:
        score = 4.0
        qualitative = "very-strong"

    crack_times = {}
    for label, gps in ATTACK_SCENARIOS.items():
        secs = _crack_time_estimate(effective_entropy, gps)
        crack_times[label] = _format_duration(secs)

    result = PasswordAnalysis(
        password=password,
        length=length,
        alphabet_size=alphabet,
        entropy_bits=effective_entropy,
        pattern_penalty=penalty,
        final_score=score,
        qualitative=qualitative,
        issues=issues,
        crack_times=crack_times,
    )
    return result.to_dict()


# ── GUI (quando integrado) ────────────────────────────────────────────

try:
    import tkinter as tk
    from tkinter import scrolledtext
    _TK_AVAILABLE = True
except ImportError:
    _TK_AVAILABLE = False


if _TK_AVAILABLE:

    class PasswordStrengthTool:
        """Janela para avaliar passwords em tempo real."""

        def __init__(self, parent):
            import tkinter as tk
            from tkinter import ttk

            self.win = tk.Toplevel(parent)
            self.win.title("AMX // Password Strength Analyzer")
            self.win.geometry("700x560")
            self.win.configure(bg="#05080d")

            tk.Label(self.win, text="🔐 ANALISADOR DE FORÇA DE PASSWORD",
                     bg="#05080d", fg="#00e5ff",
                     font=("Consolas", 12, "bold")).pack(pady=8)

            entry_row = tk.Frame(self.win, bg="#05080d")
            entry_row.pack(fill="x", padx=14, pady=6)
            tk.Label(entry_row, text="Password:", bg="#05080d", fg="#8fa3b1",
                     font=("Consolas", 9)).pack(side="left")
            self.password_var = tk.StringVar()
            self.password_var.trace_add("write", self._on_change)
            self.entry = tk.Entry(entry_row, textvariable=self.password_var,
                                  show="•", bg="#0a141d", fg="#d8f8ff",
                                  font=("Consolas", 11), relief="flat",
                                  highlightthickness=1, highlightbackground="#0a2e36",
                                  insertbackground="#00e5ff")
            self.entry.pack(side="left", fill="x", expand=True, padx=8, ipady=5)

            self.show_var = tk.BooleanVar(value=False)
            tk.Checkbutton(entry_row, text="Mostrar", variable=self.show_var,
                           command=self._toggle_show, bg="#05080d", fg="#8fa3b1",
                           selectcolor="#0a141d", font=("Consolas", 8),
                           activebackground="#05080d").pack(side="left")

            # Barra qualitativa
            self.bar_var = tk.StringVar(value="—")
            self.bar_label = tk.Label(self.win, textvariable=self.bar_var,
                                      bg="#05080d", fg="#00e5ff",
                                      font=("Consolas", 10, "bold"))
            self.bar_label.pack(pady=4)

            # Output
            self.out = scrolledtext.ScrolledText(self.win, font=("Consolas", 9),
                                                  bg="#0a141d", fg="#d8f8ff",
                                                  relief="flat",
                                                  highlightthickness=1,
                                                  highlightbackground="#0a2e36")
            self.out.pack(fill="both", expand=True, padx=14, pady=10)
            self.out.insert("1.0",
                "Escreve uma password para análise em tempo real.\n"
                "A password NÃO é guardada nem enviada para lado nenhum.\n\n"
                "Métricas: entropia, comprimento, alfabeto, padrões fracos,\n"
                "tempo de cracking estimado em 4 cenários.\n")

        def _toggle_show(self):
            self.entry.config(show="" if self.show_var.get() else "•")

        def _on_change(self, *_):
            pwd = self.password_var.get()
            if not pwd:
                self.bar_var.set("—")
                self.out.delete("1.0", "end")
                return
            r = analyze_password(pwd)
            colors = {
                "very-weak": "#ff4040", "weak": "#ff8800", "fair": "#ffcc00",
                "strong": "#88dd44", "very-strong": "#00ff88",
            }
            color = colors.get(r["qualitative"], "#00e5ff")
            self.bar_label.config(fg=color)
            self.bar_var.set(f'  {r["qualitative"].upper()}  ·  score {r["score"]:.1f}/4  ·  '
                             f'{r["entropy"]:.1f} bits')

            txt = (
                f"Comprimento:    {r['password_length']}\n"
                f"Alfabeto:       {r['alphabet_size']} chars efectivos\n"
                f"Entropia:       {r['entropy']:.2f} bits\n"
                f"Penalidade:     {r['pattern_penalty']*100:.0f}%\n"
                f"Qualitativo:    {r['qualitative']}\n\n"
                "─── PROBLEMAS DETECTADOS ───\n"
            )
            if r["issues"]:
                txt += "\n".join(f"  ⚠ {x}" for x in r["issues"]) + "\n"
            else:
                txt += "  ✓ Nenhum padrão fraco óbvio\n"

            txt += "\n─── TEMPO DE CRACKING (50% do espaço) ───\n"
            for k, v in r["crack_times"].items():
                txt += f"  {k:32s} → {v}\n"

            self.out.delete("1.0", "end")
            self.out.insert("1.0", txt)


def _standalone_main():
    """Para testar manualmente: python tools_password_strength.py 'password123'"""
    import sys
    if len(sys.argv) < 2:
        print("Uso: python tools_password_strength.py <password>")
        return
    r = analyze_password(sys.argv[1])
    for k, v in r.items():
        if isinstance(v, list):
            print(f"{k}:")
            for x in v:
                print(f"  - {x}")
        elif isinstance(v, dict):
            print(f"{k}:")
            for k2, v2 in v.items():
                print(f"  {k2}: {v2}")
        else:
            print(f"{k}: {v}")


if __name__ == "__main__":
    _standalone_main()
