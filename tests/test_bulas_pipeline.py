"""Testes automatizados 100% offline do pipeline de bulas e exibição na UI (Etapa 8).

Todos os dados de bula usados nos testes são claramente marcados como [FICTÍCIO].
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtWidgets import QApplication  # noqa: E402

from src.app.main_window import MainWindow  # noqa: E402
from src.db import check_foreign_keys, check_integrity, connect, init_database  # noqa: E402
from src.pipeline.bulas import (  # noqa: E402
    MANIFEST_FILENAME,
    NOT_EXTRACTED,
    TARGET_SECTIONS,
    extract_rdc47_sections,
    import_bulas_to_conteudo_db,
    register_bula_pdf,
)

SAMPLE_BULA_LINES = [
    "IDENTIFICACAO DO MEDICAMENTO",
    "[FICTICIO] REFALFA 50 mg",
    "1. INDICACOES",
    "[FICTICIO] Indicado para tratamento de condicao clinica de teste.",
    "2. RESULTADOS DE EFICACIA",
    "[FICTICIO] Texto de eficacia que deve ser ignorado.",
    "3. CARACTERISTICAS FARMACOLOGICAS",
    "[FICTICIO] Mecanismo de acao: inibicao seletiva de receptacao de teste.",
    "4. CONTRAINDICACOES",
    "[FICTICIO] Contraindicado em caso de hipersensibilidade conhecida.",
    "5. ADVERTENCIAS E PRECAUCOES",
    "[FICTICIO] Monitorar paciente em uso concomitante de outros agentes.",
    "7. CUIDADOS DE ARMAZENAMENTO DO MEDICAMENTO",
    "[FICTICIO] Conservar em temperatura ambiente.",
    "8. POSOLOGIA E MODO DE USAR",
    "[FICTICIO] DOSE PROIBIDA 999 MG AO DIA NAO DEVE SER EXTRAIDA.",
    "9. REACOES ADVERSAS",
    "[FICTICIO] Nausea leve e cefaleia transitoria.",
    "10. SUPERDOSE",
    "[FICTICIO] Conduta em superdose ignorada.",
]


def _write_minimal_pdf(pdf_path: Path, lines: list[str]) -> None:
    """Gera um arquivo PDF 1.4 válido e legível pelo pypdf sem dependências externas."""
    escaped = [
        ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        for ln in lines
    ]
    stream_cmds = ["BT", "/F1 10 Tf", "50 760 Td", "14 TL"]
    for idx, ln in enumerate(escaped):
        if idx == 0:
            stream_cmds.append(f"({ln}) Tj")
        else:
            stream_cmds.append(f"T* ({ln}) Tj")
    stream_cmds.append("ET")
    stream_bytes = "\n".join(stream_cmds).encode("latin-1")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        f"5 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("latin-1")
        + stream_bytes
        + b"\nendstream endobj\n",
    ]

    buf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(buf))
        buf.extend(obj)
    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(offsets)}\n".encode("latin-1"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    buf.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    pdf_path.write_bytes(bytes(buf))


def test_extract_rdc47_sections_blocks_posologia_and_marks_missing() -> None:
    """Valida extração determinística RDC 47/2009, bloqueio de posologia e 'não extraído'."""
    sections = extract_rdc47_sections("\n".join(SAMPLE_BULA_LINES))

    assert set(sections.keys()) == set(TARGET_SECTIONS)
    assert "condicao clinica de teste" in sections["indicacoes"]
    assert "Mecanismo de acao" in sections["caracteristicas_farmacologicas"]
    assert "hipersensibilidade" in sections["contraindicacoes"]
    assert "Monitorar paciente" in sections["advertencias_precaucoes"]
    assert "Nausea leve" in sections["reacoes_adversas"]

    # Seção 6 ausente -> exatamente "não extraído"
    assert sections["interacoes_medicamentosas"] == NOT_EXTRACTED

    # Nenhuma seção pode conter texto de posologia, eficácia, armazenamento ou superdose
    for content in sections.values():
        assert "DOSE PROIBIDA" not in content
        assert "999 MG" not in content
        assert "deve ser ignorado" not in content
        assert "superdose ignorada" not in content


def test_pdf_manifest_import_coverage_and_integrity(tmp_path: Path) -> None:
    """Valida registro no manifesto, extração de PDF real, cobertura e PRAGMAs em conteudo.db."""
    src_pdf = tmp_path / "bula_refalfa_ficticia.pdf"
    _write_minimal_pdf(src_pdf, SAMPLE_BULA_LINES)

    cache_bulas = tmp_path / "cache_bulas"
    entry = register_bula_pdf(
        cache_dir=cache_bulas,
        pdf_source=src_pdf,
        nome_produto="[FICTÍCIO] RefAlfa",
        principio_ativo="[FICTÍCIO] Substância Alfa",
        produto_id=1,
        numero_registro="100000001",
        data_bula="2026-12-20",
    )
    assert entry.arquivo == "bula_refalfa_ficticia.pdf"

    # Manifesto não grava caminhos absolutos
    manifest_raw = json.loads((cache_bulas / MANIFEST_FILENAME).read_text(encoding="utf-8"))
    assert manifest_raw[0]["arquivo"] == "bula_refalfa_ficticia.pdf"
    assert "/" not in manifest_raw[0]["arquivo"] and "\\" not in manifest_raw[0]["arquivo"]

    conteudo_db = tmp_path / "conteudo.db"
    report = import_bulas_to_conteudo_db(cache_dir=cache_bulas, conteudo_db_path=conteudo_db)

    assert report.total_bulas == 1
    assert report.bulas_processadas == 1
    assert report.bulas_com_erro == 0
    assert report.secoes_gravadas == 6
    assert report.cobertura_por_secao["indicacoes"] == 100.0
    assert report.cobertura_por_secao["interacoes_medicamentosas"] == 0.0
    assert report.cobertura_por_principio_ativo["[FICTÍCIO] Substância Alfa"]["reacoes_adversas"] is True
    assert (
        report.cobertura_por_principio_ativo["[FICTÍCIO] Substância Alfa"]["interacoes_medicamentosas"]
        is False
    )

    conn = connect(conteudo_db)
    try:
        assert check_integrity(conn) == ["ok"]
        assert check_foreign_keys(conn) == []
        posologia_rows = conn.execute(
            "SELECT COUNT(*) FROM secao_bula WHERE lower(secao) LIKE '%posologia%' OR conteudo LIKE '%DOSE PROIBIDA%';"
        ).fetchone()[0]
        assert posologia_rows == 0
        missing_row = conn.execute(
            "SELECT conteudo FROM secao_bula WHERE secao = 'interacoes_medicamentosas';"
        ).fetchone()
        assert missing_row["conteudo"] == NOT_EXTRACTED
    finally:
        conn.close()


def test_main_window_displays_bula_and_handles_missing_conteudo_db(tmp_path: Path) -> None:
    """Valida exibição da bula na MainWindow (com e sem conteudo.db) em modo offscreen."""
    reg_db = tmp_path / "regulatorio.db"
    init_database(reg_db, "regulatorio")
    with connect(reg_db) as conn:
        fid = conn.execute(
            "INSERT INTO fonte (nome, url, data_documento, data_coleta) VALUES (?, ?, ?, ?)",
            ("[FICTÍCIO] ANVISA", "https://ficticio.example.invalid/anvisa", "2026-12-23", "2026-12-23"),
        ).lastrowid
        pid = conn.execute(
            """
            INSERT INTO produto (
                co_seq_produto, nome_comercial, nome_normalizado, categoria_regulatoria,
                principio_ativo_texto, fonte_id
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (5001, "[FICTÍCIO] RefAlfa", "ficticio refalfa", "Novo", "[FICTÍCIO] Substância Alfa", fid),
        ).lastrowid
        conn.execute(
            "INSERT INTO registro (produto_id, numero_registro, situacao, fonte_id) VALUES (?, ?, ?, ?)",
            (pid, "100000001", "Ativo", fid),
        )

    app = QApplication.instance() or QApplication([])

    # 1. Sem conteudo.db -> 4 seções clínicas presentes com mensagem honesta sem erro
    win_no_bula = MainWindow(
        regulatorio_db_path=reg_db,
        conteudo_db_path=tmp_path / "inexistente.db",
    )
    win_no_bula.perform_search("RefAlfa")
    app.processEvents()
    assert win_no_bula.bula_badge.isHidden()
    assert "Ainda não extraído da bula" in win_no_bula.detail_body.text()
    win_no_bula.close()

    # 2. Com conteudo.db populado -> selo "Extraído automaticamente da bula" e seções visíveis
    src_pdf = tmp_path / "bula_ui.pdf"
    _write_minimal_pdf(src_pdf, SAMPLE_BULA_LINES)
    cache_bulas = tmp_path / "cache_bulas_ui"
    register_bula_pdf(
        cache_dir=cache_bulas,
        pdf_source=src_pdf,
        nome_produto="[FICTÍCIO] RefAlfa",
        principio_ativo="[FICTÍCIO] Substância Alfa",
        produto_id=pid,
        numero_registro="100000001",
        data_bula="2026-12-20",
    )
    cont_db = tmp_path / "conteudo.db"
    import_bulas_to_conteudo_db(cache_dir=cache_bulas, conteudo_db_path=cont_db)

    win_with_bula = MainWindow(regulatorio_db_path=reg_db, conteudo_db_path=cont_db)
    win_with_bula.perform_search("RefAlfa")
    app.processEvents()
    assert not win_with_bula.bula_badge.isHidden()
    assert win_with_bula.bula_badge.text() == "Extraído automaticamente da bula"
    body = win_with_bula.detail_body.text()
    assert "2026-12-20" in body
    assert "condicao clinica de teste" in body
    assert NOT_EXTRACTED in body
    assert "DOSE PROIBIDA" not in body
    win_with_bula.close()
