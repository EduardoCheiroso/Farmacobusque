"""Testes automatizados 100% offline da pesquisa por condição clínica (Etapa 10)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtWidgets import QApplication  # noqa: E402

from src.app.conteudo_repo import get_condition_detail, search_conditions  # noqa: E402
from src.app.main_window import CONDITION_PRECISION_NOTICE, MainWindow  # noqa: E402
from src.db import check_foreign_keys, check_integrity, connect, init_database  # noqa: E402
from src.pipeline.condicoes import (  # noqa: E402
    build_condicoes_in_conteudo_db,
    load_controlled_conditions,
)


def _setup_fixture_dbs(tmp_path: Path) -> tuple[Path, Path]:
    """Cria regulatorio.db e conteudo.db [FICTÍCIO] com bulas e artigos para TOC, depressão e hipertensão."""
    reg_db = tmp_path / "regulatorio.db"
    cont_db = tmp_path / "conteudo.db"
    init_database(reg_db, "regulatorio")
    init_database(cont_db, "conteudo")

    with connect(reg_db) as rconn:
        rfid = rconn.execute(
            "INSERT INTO fonte (nome, url, data_documento, data_coleta) VALUES (?, ?, ?, ?)",
            ("[FICTÍCIO] ANVISA", "https://ficticio.example.invalid/anvisa", "2026-12-23", "2026-12-23"),
        ).lastrowid

        pa_sert = rconn.execute(
            "INSERT INTO principio_ativo (nome, nome_normalizado, fonte_id) VALUES (?, ?, ?)",
            ("cloridrato de sertralina", "cloridrato de sertralina", rfid),
        ).lastrowid
        pa_fluox = rconn.execute(
            "INSERT INTO principio_ativo (nome, nome_normalizado, fonte_id) VALUES (?, ?, ?)",
            ("cloridrato de fluoxetina", "cloridrato de fluoxetina", rfid),
        ).lastrowid
        pa_los = rconn.execute(
            "INSERT INTO principio_ativo (nome, nome_normalizado, fonte_id) VALUES (?, ?, ?)",
            ("losartana potássica", "losartana potassica", rfid),
        ).lastrowid
        pa_quet = rconn.execute(
            "INSERT INTO principio_ativo (nome, nome_normalizado, fonte_id) VALUES (?, ?, ?)",
            ("hemifumarato de quetiapina", "hemifumarato de quetiapina", rfid),
        ).lastrowid

        prod_sert = rconn.execute(
            "INSERT INTO produto (co_seq_produto, nome_comercial, nome_normalizado, principio_ativo_id, principio_ativo_texto, fonte_id) "
            "VALUES (1, '[FICTÍCIO] SertRef', 'ficticio sertref', ?, 'cloridrato de sertralina', ?)",
            (pa_sert, rfid),
        ).lastrowid
        prod_los = rconn.execute(
            "INSERT INTO produto (co_seq_produto, nome_comercial, nome_normalizado, principio_ativo_id, principio_ativo_texto, fonte_id) "
            "VALUES (2, '[FICTÍCIO] LosRef', 'ficticio losref', ?, 'losartana potássica', ?)",
            (pa_los, rfid),
        ).lastrowid
        prod_quet = rconn.execute(
            "INSERT INTO produto (co_seq_produto, nome_comercial, nome_normalizado, principio_ativo_id, principio_ativo_texto, fonte_id) "
            "VALUES (3, '[FICTÍCIO] QuetRef', 'ficticio quetref', ?, 'hemifumarato de quetiapina', ?)",
            (pa_quet, rfid),
        ).lastrowid

    with connect(cont_db) as cconn:
        fbula = cconn.execute(
            "INSERT INTO fonte (nome, url, data_documento, data_coleta) VALUES (?, ?, ?, ?)",
            (
                "[FICTÍCIO] Bulário ANVISA",
                "https://consultas.anvisa.gov.br/#/bulario/q/",
                "2026-12-20",
                "2026-12-23",
            ),
        ).lastrowid
        fpub = cconn.execute(
            "INSERT INTO fonte (nome, url, data_documento, data_coleta) VALUES (?, ?, ?, ?)",
            (
                "[FICTÍCIO] PubMed",
                "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/",
                "2026-12-23",
                "2026-12-23",
            ),
        ).lastrowid

        # Bulas (secao = 'indicacoes')
        cconn.execute(
            "INSERT INTO secao_bula (produto_id, tipo_bula, secao, conteudo, data_bula, fonte_id) VALUES (?, 'profissional', 'indicacoes', ?, '2026-12-20', ?)",
            (
                prod_sert,
                "[FICTÍCIO] Indicado para tratamento do transtorno depressivo maior e do transtorno obsessivo-compulsivo (TOC).",
                fbula,
            ),
        )
        cconn.execute(
            "INSERT INTO secao_bula (produto_id, tipo_bula, secao, conteudo, data_bula, fonte_id) VALUES (?, 'profissional', 'indicacoes', ?, '2026-12-20', ?)",
            (
                prod_los,
                "[FICTÍCIO] Indicado para o tratamento da hipertensão arterial.",
                fbula,
            ),
        )
        # Seção NÃO-indicação (advertências) mencionando depressão -> NÃO deve gerar 'Indicação em bula'
        cconn.execute(
            "INSERT INTO secao_bula (produto_id, tipo_bula, secao, conteudo, data_bula, fonte_id) VALUES (?, 'profissional', 'advertencias_precaucoes', ?, '2026-12-20', ?)",
            (
                prod_quet,
                "[FICTÍCIO] Monitorar piora clínica de depressão durante o uso.",
                fbula,
            ),
        )

        # Artigos (literatura)
        cconn.execute(
            "INSERT INTO artigo (principio_ativo_id, base_origem, identificador_externo, titulo, url_artigo, fonte_id) "
            "VALUES (?, 'pubmed', '9000001', ?, 'https://pubmed.ncbi.nlm.nih.gov/9000001/', ?)",
            (pa_sert, "[FICTÍCIO] Systematic review of sertraline in obsessive-compulsive disorder (OCD)", fpub),
        )
        cconn.execute(
            "INSERT INTO artigo (principio_ativo_id, base_origem, identificador_externo, titulo, url_artigo, fonte_id) "
            "VALUES (?, 'pubmed', '9000002', ?, 'https://pubmed.ncbi.nlm.nih.gov/9000002/', ?)",
            (pa_fluox, "[FICTÍCIO] Meta-analysis of fluoxetine for major depressive disorder", fpub),
        )
        cconn.execute(
            "INSERT INTO artigo (principio_ativo_id, base_origem, identificador_externo, titulo, url_artigo, fonte_id) "
            "VALUES (?, 'pubmed', '9000003', ?, 'https://pubmed.ncbi.nlm.nih.gov/9000003/', ?)",
            (pa_los, "[FICTÍCIO] Review of losartan in arterial hypertension", fpub),
        )

    return reg_db, cont_db


def test_controlled_list_has_60_conditions() -> None:
    """Valida que a lista controlada tem exatamente 60 condições clínicas."""
    specs = load_controlled_conditions()
    assert len(specs) == 60
    nomes = {s.nome for s in specs}
    assert len(nomes) == 60
    assert all(s.sinonimos_pt and s.termos_en for s in specs)


def test_condicoes_associations_toc_depressao_hipertensao_no_mixing_no_offlabel(tmp_path: Path) -> None:
    """Testa TOC, depressão e hipertensão: rótulos separados, sem off-label e integridade OK."""
    reg_db, cont_db = _setup_fixture_dbs(tmp_path)

    report = build_condicoes_in_conteudo_db(
        conteudo_db_path=cont_db, regulatorio_db_path=reg_db
    )
    assert report.total_condicoes == 60
    assert report.associacoes_bula == 3  # sertralina (depressão + TOC) + losartana (hipertensão)
    assert report.associacoes_literatura == 3  # sertralina (TOC) + fluoxetina (depressão) + losartana (hipertensão)

    # Verifica integridade e ausência de qualquer classificação off-label
    conn = connect(cont_db)
    try:
        assert check_integrity(conn) == ["ok"]
        assert check_foreign_keys(conn) == []
        offlabel = conn.execute(
            "SELECT COUNT(*) FROM associacao_condicao WHERE lower(rotulo_exibicao) LIKE '%off%';"
        ).fetchone()[0]
        assert offlabel == 0
    finally:
        conn.close()

    # 1. TOC
    toc_hits = search_conditions(cont_db, "TOC")
    assert toc_hits and "obsessivo" in toc_hits[0].nome.lower()
    toc_detail = get_condition_detail(cont_db, reg_db, toc_hits[0].condicao_id)
    assert toc_detail is not None
    assert any("sertralina" in a.nome_principio_ou_produto.lower() for a in toc_detail.indicacoes_bula)
    assert any("sertralina" in a.nome_principio_ou_produto.lower() for a in toc_detail.estudados_literatura)

    # 2. Depressão (sertralina em bula; fluoxetina APENAS em literatura; quetiapina ausente de bula)
    dep_hits = search_conditions(cont_db, "depressão")
    assert dep_hits and "depressão" in dep_hits[0].nome.lower()
    dep_detail = get_condition_detail(cont_db, reg_db, dep_hits[0].condicao_id)
    assert dep_detail is not None
    bula_names = [a.nome_principio_ou_produto.lower() for a in dep_detail.indicacoes_bula]
    lit_names = [a.nome_principio_ou_produto.lower() for a in dep_detail.estudados_literatura]
    assert any("sertralina" in n for n in bula_names)
    assert not any("fluoxetina" in n for n in bula_names)
    assert not any("quetiapina" in n for n in bula_names)
    assert any("fluoxetina" in n for n in lit_names)

    # 3. Hipertensão
    has_hits = search_conditions(cont_db, "hipertensão")
    assert has_hits and "hipertensão" in has_hits[0].nome.lower()
    has_detail = get_condition_detail(cont_db, reg_db, has_hits[0].condicao_id)
    assert has_detail is not None
    assert any("losartana" in a.nome_principio_ou_produto.lower() for a in has_detail.indicacoes_bula)
    assert any("losartana" in a.nome_principio_ou_produto.lower() for a in has_detail.estudados_literatura)


def test_main_window_searches_and_displays_conditions_and_works_without_conditions(tmp_path: Path) -> None:
    """Valida busca por condição na MainWindow (offscreen) e funcionamento sem conteudo.db."""
    reg_db, cont_db = _setup_fixture_dbs(tmp_path)
    build_condicoes_in_conteudo_db(conteudo_db_path=cont_db, regulatorio_db_path=reg_db)

    app = QApplication.instance() or QApplication([])
    window = MainWindow(regulatorio_db_path=reg_db, conteudo_db_path=cont_db)

    # Busca por "TOC" na barra única encontra a condição e exibe os dois blocos separados
    count = window.perform_search("TOC")
    app.processEvents()
    assert count >= 1
    assert window.results_list.item(0).text().startswith("[Condição]")
    body = window.detail_body.text()
    assert CONDITION_PRECISION_NOTICE in body
    assert "Indicação em bula" in body
    assert "Estudado na literatura" in body
    assert "cloridrato de sertralina" in body
    assert "https://pubmed.ncbi.nlm.nih.gov/9000001/" in body
    window.close()

    # Sem conteudo.db -> app continua funcionando normalmente sem erro
    win_no_cond = MainWindow(
        regulatorio_db_path=reg_db, conteudo_db_path=tmp_path / "sem_conteudo.db"
    )
    assert win_no_cond.perform_search("TOC") == 0
    win_no_cond.close()
