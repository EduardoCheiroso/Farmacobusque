"""Testes automatizados 100% offline do pipeline de literatura e seção Literatura na UI (Etapa 9)."""

from __future__ import annotations

import io
import json
import os
import sys
import urllib.parse
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtWidgets import QApplication  # noqa: E402

from src.app.main_window import LITERATURE_NOTICE, MainWindow  # noqa: E402
from src.db import check_foreign_keys, check_integrity, connect, init_database  # noqa: E402
from src.pipeline.literatura import (  # noqa: E402
    MAX_ARTICLES_PER_PA,
    PubMedConfig,
    import_pubmed_for_principios,
    import_scielo_codes,
)


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._buf = io.BytesIO(json.dumps(payload).encode("utf-8"))

    def read(self) -> bytes:
        return self._buf.read()

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        self._buf.close()


def _make_pubmed_opener(requested_urls: list[str], total_pmids: int = 25):
    """Cria opener fake que simula esearch.fcgi (25 PMIDs) e esummary.fcgi."""
    pmids = [str(43000000 + i) for i in range(total_pmids)]

    def _opener(req, timeout=20.0):
        url = req.full_url
        requested_urls.append(url)
        parsed = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(parsed.query)

        if "esearch.fcgi" in parsed.path:
            retmax = int(qs.get("retmax", ["20"])[0])
            return _FakeResponse(
                {
                    "header": {"type": "esearch", "version": "0.3"},
                    "esearchresult": {"count": str(len(pmids)), "idlist": pmids[:retmax]},
                }
            )

        if "esummary.fcgi" in parsed.path:
            ids = qs.get("id", [""])[0].split(",")
            result: dict[str, object] = {"uids": ids}
            for idx, pid in enumerate(ids):
                result[pid] = {
                    "uid": pid,
                    "pubdate": f"2026 Dec {1 + (idx % 20):02d}",
                    "source": "J Test Med",
                    "fulljournalname": "Journal of Testing Medicine",
                    "authors": [{"name": "Silva A"}, {"name": "Souza B"}],
                    "title": f"[FICTÍCIO] Revisão sistemática de teste #{idx + 1}.",
                    "lang": ["eng"],
                    "articleids": [
                        {"idtype": "pubmed", "value": pid},
                        {"idtype": "doi", "value": f"10.0000/fict.{pid}"},
                    ],
                }
            return _FakeResponse({"header": {"type": "esummary", "version": "0.3"}, "result": result})

        raise AssertionError(f"Endpoint inesperado: {url}")

    return _opener


def test_pubmed_config_rate_limit_and_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Valida limites 3 req/s sem chave e 10 req/s com PUBMED_API_KEY."""
    monkeypatch.delenv("PUBMED_API_KEY", raising=False)
    monkeypatch.setenv("PUBMED_TOOL", "FarmacobusqueTest")
    monkeypatch.setenv("PUBMED_EMAIL", "teste@example.invalid")
    cfg_no_key = PubMedConfig.from_env()
    assert cfg_no_key.max_requests_per_second == 3.0
    assert cfg_no_key.api_key is None
    assert cfg_no_key.tool == "FarmacobusqueTest"

    monkeypatch.setenv("PUBMED_API_KEY", "chave-ficticia-123")
    cfg_with_key = PubMedConfig.from_env()
    assert cfg_with_key.max_requests_per_second == 10.0
    assert cfg_with_key.api_key == "chave-ficticia-123"


def test_pubmed_pipeline_limit_20_cache_no_abstracts_and_integrity(tmp_path: Path) -> None:
    """Valida teto de 20 artigos, parâmetros tool/email, cache em disco, sem abstracts e integridade."""
    requested_urls: list[str] = []
    opener = _make_pubmed_opener(requested_urls, total_pmids=25)
    conteudo_db = tmp_path / "conteudo.db"
    cache_dir = tmp_path / "cache_lit"
    cfg = PubMedConfig(tool="Farmacobusque", email="contato@example.invalid", api_key=None)

    # 1ª execução: consulta opener fake e grava cache em disco
    report1 = import_pubmed_for_principios(
        principios=[(10, "sertralina")],
        conteudo_db_path=conteudo_db,
        cache_dir=cache_dir,
        config=cfg,
        max_per_pa=25,  # deve ser limitado automaticamente a 20
        opener=opener,
        sleep_fn=lambda _s: None,
    )

    assert report1.principios_processados == 1
    assert report1.artigos_gravados == MAX_ARTICLES_PER_PA == 20
    assert report1.network_calls == 2  # 1 esearch (revisões já atingiu 20) + 1 esummary
    assert len(requested_urls) == 2
    assert all("tool=Farmacobusque" in u and "email=contato%40example.invalid" in u for u in requested_urls)

    # 2ª execução: 100% atendida pelo cache em disco (0 chamadas de rede)
    report2 = import_pubmed_for_principios(
        principios=[(10, "sertralina")],
        conteudo_db_path=conteudo_db,
        cache_dir=cache_dir,
        config=cfg,
        max_per_pa=20,
        opener=opener,
        sleep_fn=lambda _s: None,
    )
    assert report2.network_calls == 0
    assert report2.cache_hits == 2
    assert len(requested_urls) == 2

    # Valida conteúdo no banco: 20 artigos, nenhum resumo/abstract, URLs válidas e PRAGMAs OK
    conn = connect(conteudo_db)
    try:
        assert check_integrity(conn) == ["ok"]
        assert check_foreign_keys(conn) == []
        total = conn.execute("SELECT COUNT(*) FROM artigo WHERE base_origem = 'pubmed';").fetchone()[0]
        assert total == 20
        with_abstract = conn.execute(
            "SELECT COUNT(*) FROM artigo WHERE base_origem = 'pubmed' AND resumo IS NOT NULL;"
        ).fetchone()[0]
        assert with_abstract == 0
        sample = conn.execute("SELECT url_artigo, doi, rotulo_origem FROM artigo LIMIT 1;").fetchone()
        assert sample["url_artigo"].startswith("https://pubmed.ncbi.nlm.nih.gov/")
        assert sample["doi"].startswith("10.0000/fict.")
        assert sample["rotulo_origem"] == "Estudado na literatura"
    finally:
        conn.close()


def test_scielo_optional_collector_offline(tmp_path: Path) -> None:
    """Valida coletor modular opcional da SciELO ArticleMeta API por código PID."""
    scielo_payload = {
        "code": "S1679-45082025000100414",
        "publication_year": "2025",
        "publication_date": "2025",
        "doi": "10.0000/fict.scielo.001",
        "fulltexts": {"html": {"pt": "https://www.scielo.br/scielo.php?script=sci_arttext&pid=S1679-45082025000100414"}},
        "title": {"v541": [{"_": "BY"}]},
        "article": {
            "v12": [{"l": "pt", "_": "[FICTÍCIO] Estudo clínico na SciELO"}],
            "v10": [{"s": "Pereira", "n": "M."}],
            "v30": [{"_": "einstein (São Paulo)"}],
        },
    }
    calls = 0

    def _scielo_opener(req, timeout=20.0):
        nonlocal calls
        calls += 1
        return _FakeResponse(scielo_payload)

    conteudo_db = tmp_path / "conteudo_scielo.db"
    cache_dir = tmp_path / "cache_scielo"

    r1 = import_scielo_codes(
        pa_codes=[(10, ["S1679-45082025000100414"])],
        conteudo_db_path=conteudo_db,
        cache_dir=cache_dir,
        opener=_scielo_opener,
    )
    assert r1.scielo_gravados == 1
    assert calls == 1

    # Segunda chamada usa cache
    r2 = import_scielo_codes(
        pa_codes=[(10, ["S1679-45082025000100414"])],
        conteudo_db_path=conteudo_db,
        cache_dir=cache_dir,
        opener=_scielo_opener,
    )
    assert r2.cache_hits == 1
    assert calls == 1


def test_main_window_displays_literature_section_and_empty_fallback(tmp_path: Path) -> None:
    """Valida exibição da seção Literatura na MainWindow (com e sem artigos) em offscreen."""
    reg_db = tmp_path / "regulatorio.db"
    init_database(reg_db, "regulatorio")
    with connect(reg_db) as conn:
        fid = conn.execute(
            "INSERT INTO fonte (nome, url, data_documento, data_coleta) VALUES (?, ?, ?, ?)",
            ("[FICTÍCIO] ANVISA", "https://ficticio.example.invalid/anvisa", "2026-12-23", "2026-12-23"),
        ).lastrowid
        pa_id = conn.execute(
            "INSERT INTO principio_ativo (nome, nome_normalizado, fonte_id) VALUES (?, ?, ?)",
            ("sertralina", "sertralina", fid),
        ).lastrowid
        pid = conn.execute(
            """
            INSERT INTO produto (
                co_seq_produto, nome_comercial, nome_normalizado, categoria_regulatoria,
                principio_ativo_id, principio_ativo_texto, fonte_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (7001, "[FICTÍCIO] SertTeste", "ficticio sertteste", "Novo", pa_id, "sertralina", fid),
        ).lastrowid
        conn.execute(
            "INSERT INTO registro (produto_id, numero_registro, situacao, fonte_id) VALUES (?, ?, ?, ?)",
            (pid, "100007001", "Ativo", fid),
        )

    app = QApplication.instance() or QApplication([])

    # 1. Sem conteudo.db -> bloco 'Literatura' oculto sem erro
    win_empty = MainWindow(regulatorio_db_path=reg_db, conteudo_db_path=tmp_path / "ausente.db")
    win_empty.perform_search("SertTeste")
    app.processEvents()
    assert win_empty.literature_badge.isHidden()
    assert "<h3>Literatura</h3>" not in win_empty.detail_body.text()
    win_empty.close()

    # 2. Com artigos do PubMed em conteudo.db -> selo, aviso obrigatório e links clicáveis
    cont_db = tmp_path / "conteudo.db"
    import_pubmed_for_principios(
        principios=[(pa_id, "sertralina")],
        conteudo_db_path=cont_db,
        cache_dir=tmp_path / "cache_ui_lit",
        max_per_pa=3,
        opener=_make_pubmed_opener([], total_pmids=5),
        sleep_fn=lambda _s: None,
    )

    win_lit = MainWindow(regulatorio_db_path=reg_db, conteudo_db_path=cont_db)
    win_lit.perform_search("SertTeste")
    app.processEvents()
    assert not win_lit.literature_badge.isHidden()
    assert win_lit.literature_badge.text() == "Estudado na literatura"
    body = win_lit.detail_body.text()
    assert LITERATURE_NOTICE in body
    assert "https://pubmed.ncbi.nlm.nih.gov/43000000/" in body
    assert "Revisão sistemática de teste #1" in body
    win_lit.close()
