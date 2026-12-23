"""Testes automatizados offline do motor de busca FTS5 (Etapa 7)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtWidgets import QApplication  # noqa: E402

from src.app.main_window import MainWindow  # noqa: E402
from src.db import (  # noqa: E402
    check_foreign_keys,
    check_integrity,
    connect,
    init_database,
    levenshtein_distance,
    rebuild_fts_index,
    search_regulatorio_fts,
)
from src.pipeline.anvisa import ANVISA_CSV_URL, DownloadMetadata, import_anvisa_csv  # noqa: E402

FIXTURE_CSV = Path(__file__).resolve().parent / "fixtures" / "anvisa_sample.csv"


def _create_acceptance_db(tmp_path: Path) -> Path:
    """Cria regulatorio.db de teste (dados marcados [FICTÍCIO] para aceite offline)."""
    db_path = tmp_path / "regulatorio_fts.db"
    assert init_database(db_path, "regulatorio") == 2

    with connect(db_path) as conn:
        fid = conn.execute(
            "INSERT INTO fonte (nome, url, data_documento, data_coleta) VALUES (?, ?, ?, ?)",
            ("[FICTÍCIO] ANVISA FTS", "https://ficticio.example.invalid/anvisa", "2026-12-23", "2026-12-23"),
        ).lastrowid

        pa_sert = conn.execute(
            "INSERT INTO principio_ativo (nome, nome_normalizado, codigo_atc, fonte_id) VALUES (?, ?, ?, ?)",
            ("cloridrato de sertralina", "cloridrato de sertralina", "N06AB06", fid),
        ).lastrowid
        conn.execute(
            "INSERT INTO sinonimo (principio_ativo_id, termo, termo_normalizado, fonte_id) VALUES (?, ?, ?, ?)",
            (pa_sert, "sertralina cloridrato sinônimo", "sertralina cloridrato sinonimo", fid),
        )

        pa_cap = conn.execute(
            "INSERT INTO principio_ativo (nome, nome_normalizado, codigo_atc, fonte_id) VALUES (?, ?, ?, ?)",
            ("captopril", "captopril", "C09AA01", fid),
        ).lastrowid

        pa_amb1 = conn.execute(
            "INSERT INTO principio_ativo (nome, nome_normalizado, codigo_atc, fonte_id) VALUES (?, ?, ?, ?)",
            ("ácido acetilsalicílico", "acido acetilsalicilico", "N02BA01", fid),
        ).lastrowid
        pa_amb2 = conn.execute(
            "INSERT INTO principio_ativo (nome, nome_normalizado, codigo_atc, fonte_id) VALUES (?, ?, ?, ?)",
            ("ácido ascórbico", "acido ascorbico", "A11GA01", fid),
        ).lastrowid

        fab_pfizer = conn.execute(
            "INSERT INTO fabricante (razao_social, cnpj, fonte_id) VALUES (?, ?, ?)",
            ("LABORATORIO PFIZER EXEMPLO LTDA", "00000000000101", fid),
        ).lastrowid
        fab_gen = conn.execute(
            "INSERT INTO fabricante (razao_social, cnpj, fonte_id) VALUES (?, ?, ?)",
            ("EMS GENERICOS EXEMPLO S/A", "00000000000102", fid),
        ).lastrowid

        rows = [
            (101, "ZOLOFT", "zoloft", "Novo", pa_sert, "cloridrato de sertralina", fab_pfizer, "102160011", "Ativo"),
            (
                102,
                "cloridrato de sertralina",
                "cloridrato de sertralina",
                "Genérico",
                pa_sert,
                "cloridrato de sertralina",
                fab_gen,
                "102350022",
                "Ativo",
            ),
            (103, "CAPTOPRIL", "captopril", "Genérico", pa_cap, "captopril", fab_gen, "113430207", "Ativo"),
            (104, "DORFLEXINA EXEMPLO", "dorflexina exemplo", "Similar", pa_amb1, "ácido acetilsalicílico", fab_gen, "100000104", "Ativo"),
            (105, "DORFLEXINA VIT", "dorflexina vit", "Similar", pa_amb2, "ácido ascórbico", fab_gen, "100000105", "Ativo"),
        ]
        for co_seq, nome, norm, cat, pa_id, pa_txt, fab_id, reg_num, sit in rows:
            pid = conn.execute(
                """
                INSERT INTO produto (
                    co_seq_produto, nome_comercial, nome_normalizado, categoria_regulatoria,
                    principio_ativo_id, principio_ativo_texto, fabricante_id, fonte_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (co_seq, nome, norm, cat, pa_id, pa_txt, fab_id, fid),
            ).lastrowid
            conn.execute(
                "INSERT INTO registro (produto_id, numero_registro, situacao, fonte_id) VALUES (?, ?, ?, ?)",
                (pid, reg_num, sit, fid),
            )

        rebuild_fts_index(conn)
        assert check_integrity(conn) == ["ok"]
        assert check_foreign_keys(conn) == []

    return db_path


def test_levenshtein_distance_bounded() -> None:
    assert levenshtein_distance("zolof", "zoloft") == 1
    assert levenshtein_distance("sertralna", "sertralina") == 1
    assert levenshtein_distance("abc", "xyz", max_dist=2) > 2


def test_fts5_acceptance_criteria_under_200ms(tmp_path: Path) -> None:
    """Critérios de aceite: sertralina, cloridrato de sertralina, Zoloft, genérico e zolof < 200 ms."""
    db_path = _create_acceptance_db(tmp_path)

    # 1. "sertralina"
    r1 = search_regulatorio_fts(db_path, "sertralina")
    assert r1.elapsed_ms < 200.0
    assert any("sertralina" in i.principio_ativo.lower() for i in r1.items)

    # 2. "cloridrato de sertralina"
    r2 = search_regulatorio_fts(db_path, "cloridrato de sertralina")
    assert r2.elapsed_ms < 200.0
    assert len(r2.items) >= 2
    assert r2.items[0].nome_comercial.lower() == "cloridrato de sertralina"

    # 3. "Zoloft" (match exato no topo)
    r3 = search_regulatorio_fts(db_path, "Zoloft")
    assert r3.elapsed_ms < 200.0
    assert len(r3.items) >= 1
    assert r3.items[0].nome_comercial == "ZOLOFT"
    assert not r3.used_fuzzy

    # 4. Genérico específico ("CAPTOPRIL")
    r4 = search_regulatorio_fts(db_path, "captopril")
    assert r4.elapsed_ms < 200.0
    assert any(i.nome_comercial == "CAPTOPRIL" and i.categoria_regulatoria == "Genérico" for i in r4.items)

    # 5. "zolof" (prefixo/erro no fim -> retorna ZOLOFT em < 200 ms)
    r5 = search_regulatorio_fts(db_path, "zolof")
    assert r5.elapsed_ms < 200.0
    assert any(i.nome_comercial == "ZOLOFT" for i in r5.items)

    # 6. "zolft" (erro no meio -> aciona fallback fuzzy e retorna ZOLOFT em < 200 ms)
    r6 = search_regulatorio_fts(db_path, "zolft")
    assert r6.elapsed_ms < 200.0
    assert r6.used_fuzzy is True
    assert any(i.nome_comercial == "ZOLOFT" for i in r6.items)


def test_fts5_diacritics_synonyms_manufacturer_and_ambiguity_ui(tmp_path: Path) -> None:
    """Valida busca sem acento, por sinônimo, por fabricante e aviso discreto de ambiguidade na UI."""
    db_path = _create_acceptance_db(tmp_path)

    # Sem acento
    r_acc = search_regulatorio_fts(db_path, "acido acetilsalicilico")
    assert any("acetilsalicílico" in i.principio_ativo.lower() for i in r_acc.items)

    # Por sinônimo
    r_sin = search_regulatorio_fts(db_path, "sinonimo")
    assert any("sertralina" in i.principio_ativo.lower() for i in r_sin.items)

    # Por fabricante
    r_fab = search_regulatorio_fts(db_path, "pfizer")
    assert any(i.nome_comercial == "ZOLOFT" for i in r_fab.items)

    # Termo ambíguo (múltiplos princípios ativos distintos) -> aviso na UI
    r_amb = search_regulatorio_fts(db_path, "dorflexina")
    assert r_amb.ambiguous is True
    assert r_amb.ambiguity_notice is not None

    app = QApplication.instance() or QApplication([])
    window = MainWindow(regulatorio_db_path=db_path)
    window.perform_search("dorflexina")
    app.processEvents()
    assert not window.search_notice_label.isHidden()
    assert "ambíguo" in window.search_notice_label.text().lower()
    window.close()


def test_fts5_rebuilt_automatically_on_anvisa_import(tmp_path: Path) -> None:
    """Garante que import_anvisa_csv popula produto_fts e mantém integridade."""
    db_path = tmp_path / "regulatorio_real.db"
    meta = DownloadMetadata(url=ANVISA_CSV_URL, data_coleta="2026-12-23")
    import_anvisa_csv(csv_path=FIXTURE_CSV, db_path=db_path, metadata=meta)

    resp = search_regulatorio_fts(db_path, "captopril")
    assert resp.elapsed_ms < 200.0
    assert any("captopril" in i.nome_comercial.lower() for i in resp.items)

    conn = connect(db_path)
    try:
        assert check_integrity(conn) == ["ok"]
        assert check_foreign_keys(conn) == []
    finally:
        conn.close()
