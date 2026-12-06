"""airpdf.py — Gerador de PDF mínimo, sem dependências externas."""
from __future__ import annotations

import datetime as _dt
import json
import os

A4 = (595.28, 841.89)
MARGIN = 48.0
FONT_WIDTH = {"F1": 0.50, "F2": 0.56, "F3": 0.60}


def _rgb(color: str) -> tuple[float, float, float]:
    color = (color or "#000000").lstrip("#")
    if len(color) == 3:
        color = "".join(c * 2 for c in color)
    if len(color) != 6:
        color = "000000"
    try:
        return tuple(int(color[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except ValueError:
        return (0.0, 0.0, 0.0)


def _pdf_text(value) -> str:
    text = str(value).encode("cp1252", "replace").decode("latin-1")
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def wrap_text(text: str, width: float, size: float, font: str = "F1") -> list[str]:
    """Quebra texto em linhas aproximadas (largura média por carácter)."""
    text = "" if text is None else str(text)
    max_chars = max(12, int(width / max(1.0, size * FONT_WIDTH.get(font, 0.5))))
    lines: list[str] = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if not raw:
            lines.append("")
            continue
        current = ""
        for word in raw.split():
            if not current:
                current = word
            elif len(current) + 1 + len(word) <= max_chars:
                current += " " + word
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


class PDF:
    """Documento PDF simples: texto, linhas, retângulos e paginação."""

    def __init__(self, title: str = "", author: str = "AmX Corporative Lda"):
        self.title = title
        self.author = author
        self.width, self.height = A4
        self.margin = MARGIN
        self.pages: list[list[str]] = []
        self.new_page()

    def new_page(self):
        self.pages.append([])
        self.y = self.height - self.margin
        return self

    def _ensure(self, height: float):
        if self.y - height < self.margin:
            self.new_page()

    def text(self, x: float, y: float, value, size: float = 10,
             font: str = "F1", color: str = "#17232e"):
        r, g, b = _rgb(color)
        font = font if font in FONT_WIDTH else "F1"
        cmd = (f"BT /{font} {size:.2f} Tf {r:.4f} {g:.4f} {b:.4f} rg "
               f"1 0 0 1 {x:.2f} {y:.2f} Tm ({_pdf_text(value)}) Tj ET")
        self.pages[-1].append(cmd)

    def line(self, x1, y1, x2, y2, color: str = "#c9d4df", width: float = 0.8):
        r, g, b = _rgb(color)
        self.pages[-1].append(
            f"{r:.4f} {g:.4f} {b:.4f} RG {width:.2f} w {x1:.2f} {y1:.2f} m "
            f"{x2:.2f} {y2:.2f} l S"
        )

    def rect(self, x, y, w, h, fill: str = "#eef4f8", stroke: str | None = None):
        r, g, b = _rgb(fill)
        self.pages[-1].append(f"{r:.4f} {g:.4f} {b:.4f} rg {x:.2f} {y:.2f} {w:.2f} {h:.2f} re f")
        if stroke:
            rr, gg, bb = _rgb(stroke)
            self.pages[-1].append(
                f"{rr:.4f} {gg:.4f} {bb:.4f} RG {x:.2f} {y:.2f} {w:.2f} {h:.2f} re S"
            )

    def heading(self, value, size: float = 18, color: str = "#0b5f7a"):
        self._ensure(size + 12)
        self.text(self.margin, self.y - size, value, size, "F2", color)
        self.y -= size + 12

    def paragraph(self, value, size: float = 10, leading: float = 14,
                  color: str = "#17232e", font: str = "F1"):
        for line in wrap_text(value, self.width - 2 * self.margin, size, font):
            self._ensure(leading)
            self.text(self.margin, self.y - leading, line, size, font, color)
            self.y -= leading

    def key_values(self, pairs, size: float = 10, key_color: str = "#0b5f7a",
                   value_color: str = "#17232e"):
        for key, value in pairs:
            self._ensure(18)
            self.text(self.margin, self.y - 12, f"{key}:", size, "F2", key_color)
            self.text(self.margin + 130, self.y - 12, value, size, "F1", value_color)
            self.y -= 18

    def divider(self):
        self._ensure(12)
        self.y -= 6
        self.line(self.margin, self.y, self.width - self.margin, self.y)
        self.y -= 6

    def save(self, path: str) -> str:
        path = os.path.abspath(path)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        objects: list[bytes] = []
        page_count = len(self.pages)
        first_page = 6
        kids = " ".join(f"{first_page + i * 2} 0 R" for i in range(page_count))

        objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
        objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {page_count} >>".encode("latin-1"))
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>")

        for index, commands in enumerate(self.pages):
            content_num = first_page + index * 2 + 1
            objects.append(
                (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.width:.2f} {self.height:.2f}] "
                 f"/Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R >> >> "
                 f"/Contents {content_num} 0 R >>").encode("latin-1")
            )
            stream = "\n".join(commands).encode("latin-1", "replace")
            objects.append(b"<< /Length " + str(len(stream)).encode("latin-1") +
                           b" >>\nstream\n" + stream + b"\nendstream")

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for num, obj in enumerate(objects, start=1):
            offsets.append(len(out))
            out += f"{num} 0 obj\n".encode("latin-1") + obj + b"\nendobj\n"
        xref = len(out)
        out += f"xref\n0 {len(objects) + 1}\n".encode("latin-1")
        out += b"0000000000 65535 f \n"
        for offset in offsets[1:]:
            out += f"{offset:010d} 00000 n \n".encode("latin-1")
        out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
                f"startxref\n{xref}\n%%EOF\n").encode("latin-1")
        with open(path, "wb") as fh:
            fh.write(out)
        return path


def write_case_report(path: str, case_title: str, case: dict, records: list,
                      generated_at: str | None = None) -> str:
    """Relatório de caso OSINT com metadados, JSON e registos."""
    pdf = PDF(title=f"Relatório — {case_title}")
    pdf.heading("AmX Corporative Lda", 20, "#0b5f7a")
    pdf.paragraph("OSINIT // AIRES — Relatório de Investigação", 10, 14, "#5b6b78")
    pdf.divider()
    pdf.heading(case_title or "Caso sem título", 16)
    pdf.key_values([
        ("Gerado em", generated_at or _dt.datetime.now().strftime("%d/%m/%Y %H:%M")),
        ("Registos", str(len(records or []))),
    ])
    pdf.divider()

    pdf.heading("Dados do caso", 13)
    try:
        texto = json.dumps(case or {}, ensure_ascii=False, indent=2)
    except Exception:
        texto = str(case)
    pdf.paragraph(texto, 8.5, 11.5, "#17232e", "F3")
    pdf.y -= 8

    pdf.heading("Registos", 13)
    if not records:
        pdf.paragraph("Sem registos.", 10, 14, "#5b6b78")
    for index, record in enumerate(records or [], start=1):
        if isinstance(record, dict):
            titulo = (record.get("titulo") or record.get("tipo")
                      or record.get("fonte") or f"Registo {index}")
            detalhe = record.get("descricao") or record.get("valor") or ""
        else:
            titulo, detalhe = f"Registo {index}", str(record)
        pdf._ensure(34)
        pdf.text(pdf.margin, pdf.y - 11, f"{index:02d}. {titulo}", 10, "F2", "#0b5f7a")
        pdf.y -= 16
        if detalhe:
            pdf.paragraph(detalhe, 9, 12.5, "#17232e")
        pdf.divider()

    pdf._ensure(26)
    pdf.text(pdf.margin, pdf.y - 12,
             "Documento gerado automaticamente pela aplicação AmX Corporative Lda.",
             8, "F1", "#5b6b78")
    return pdf.save(path)
