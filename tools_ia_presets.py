"""tools_ia_presets.py — Presets de prompts, estimativa de tokens e exportação Markdown para IA."""
from __future__ import annotations

from typing import Any

IA_PROMPT_PRESETS: dict[str, str] = {
    "OSINT & Investigação": (
        "És um analista de OSINT. Estrutura a resposta com: 1) Factos verificáveis, "
        "2) Hipóteses, 3) Próximos passos de verificação. Sê objetivo."
    ),
    "Análise Forense / Logs": (
        "Analisa os logs ou artefactos fornecidos. Identifica anomalias, IOCs (IPs, domínios, hashes), "
        "linha temporal e severidade."
    ),
    "Resumo Executivo": (
        "Resume o conteúdo em português claro, com no máximo 5 pontos-chave e uma conclusão prática."
    ),
    "Revisão de Código": (
        "Revê o código apresentado focando em bugs, segurança, performance e clareza. "
        "Sugere correções concretas."
    ),
}


def estimate_tokens(text: str) -> dict[str, int]:
    """Estima contagem de caracteres, palavras e tokens aproximados (~4 chars/token)."""
    raw = text or ""
    chars = len(raw)
    words = len(raw.split()) if raw.strip() else 0
    tokens = max(1, (chars + 3) // 4) if chars > 0 else 0
    return {"chars": chars, "words": words, "tokens": tokens}


def export_thread_markdown(title: str, messages: list[dict[str, Any]]) -> str:
    """Exporta uma conversa de IA para formato Markdown legível."""
    lines = [f"# {title or 'Conversa IA'}", ""]
    for msg in messages or []:
        role = str(msg.get("role", "user")).upper()
        content = str(msg.get("content", "")).strip()
        lines.append(f"## {role}")
        lines.append(content)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
