"""Testes para airpdf.py."""

from __future__ import annotations

import os

import airpdf


def test_wrap_text_respects_width():
    lines = airpdf.wrap_text("palavra " * 80, 300, 10)
    assert len(lines) > 1
    assert all(len(line) <= 70 for line in lines)


def test_pdf_contains_header_and_eof(tmp_dir):
    pdf = airpdf.PDF(title="Teste")
    pdf.heading("Olá")
    pdf.paragraph("Linha com acentuação: ção, ã, é.")
    path = pdf.save(os.path.join(tmp_dir, "teste.pdf"))
    with open(path, "rb") as fh:
        data = fh.read()
    assert data.startswith(b"%PDF-1.4")
    assert data.rstrip().endswith(b"%%EOF")
    assert b"/Type /Page " in data
    assert data.count(b"/Type /Page ") == 1


def test_case_report_paginates(tmp_dir):
    records = [{"titulo": f"Registo {i}", "descricao": "detalhe " * 40}
               for i in range(40)]
    path = airpdf.write_case_report(
        os.path.join(tmp_dir, "relatorio.pdf"),
        "Caso de teste",
        {"alvo": "exemplo", "notas": "x" * 500},
        records,
        generated_at="06/12/2026 12:00",
    )
    assert os.path.getsize(path) > 1000
    with open(path, "rb") as fh:
        data = fh.read()
    assert data.count(b"/Type /Page ") > 1
    assert b"Caso de teste" in data
