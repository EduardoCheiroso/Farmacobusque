"""Testes automatizados offline do importador da ANVISA (Etapa 4).

Usa amostra real extraída de TA_CONSULTA_MEDICAMENTOS.CSV em tests/fixtures/anvisa_sample.csv,
sem depender de acesso à internet durante a execução do pytest.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.db.connection import check_foreign_keys, check_integrity, connect  # noqa: E402
from src.pipeline.anvisa import (  # noqa: E402
    ANVISA_CSV_URL,
    DownloadMetadata,
    SchemaValidationError,
    import_anvisa_csv,
    normalize_cnpj,
    normalize_key,
    parse_anvisa_date,
    split_csv_list,
    validate_csv_columns,
)

FIXTURE_CSV = Path(__file__).resolve().parent / "fixtures" / "anvisa_sample.csv"


def test_normalize_helpers() -> None:
    """Valida normalização de textos, entidades HTML, CNPJ, listas e datas da ANVISA."""
    from src.pipeline.anvisa import clean_text

    assert clean_text("&#193;gua para inje&#231;&#227;o") == "Água para injeção"
    assert normalize_key("  Ácido Acetilsalicílico  ") == "acido acetilsalicilico"
    assert normalize_cnpj("45.987.013/0001-34") == "45987013000134"
    assert split_csv_list("dipirona, dipirona, paracetamol") == ["dipirona", "paracetamol"]
    assert parse_anvisa_date("29/10/2018 00:00:00") == "2018-10-29"
    assert parse_anvisa_date("23/12/2026 07:01:48") == "2026-12-23 07:01:48"


def test_validate_csv_columns_rejects_missing_columns(tmp_path: Path) -> None:
    """Valida que CSV com colunas ausentes falha antes de gravar no banco."""
    bad_csv = tmp_path / "invalido.csv"
    bad_csv.write_text("NO_PRODUTO;NU_REGISTRO_PRODUTO\nA;1\n", encoding="iso-8859-1")

    with pytest.raises(SchemaValidationError, match="Colunas obrigatórias ausentes"):
        import_anvisa_csv(csv_path=bad_csv, db_path=tmp_path / "regulatorio.db")

    with pytest.raises(SchemaValidationError):
        validate_csv_columns([])


def test_import_real_anvisa_sample_offline(tmp_path: Path) -> None:
    """Importa amostra real da ANVISA offline e verifica relações, metadados e integridade."""
    assert FIXTURE_CSV.exists(), "Fixture real da ANVISA não encontrada"
    db_path = tmp_path / "regulatorio.db"
    meta = DownloadMetadata(
        url=ANVISA_CSV_URL,
        data_coleta="2026-12-23",
        etag='"amostra-etag-real"',
        last_modified="Wed, 23 Dec 2026 10:01:39 GMT",
        sha256="0" * 64,
        content_length=FIXTURE_CSV.stat().st_size,
    )

    report = import_anvisa_csv(csv_path=FIXTURE_CSV, db_path=db_path, metadata=meta)

    assert report.rows_read == 46
    assert report.rows_imported >= 30
    assert report.rows_rejected >= 1
    assert "nome_produto_nao_declarado" in report.rejection_reasons or "categoria_nao_medicamento" in report.rejection_reasons
    assert report.counts["fonte"] == 1
    assert report.counts["produto"] == report.rows_imported
    assert report.counts["principio_ativo"] > 0
    assert report.counts["fabricante"] > 0
    assert report.counts["registro"] > 0
    assert report.counts["apresentacao"] > 0
    assert report.counts["relacao_produto"] > 0
    assert report.relacoes_breakdown["referencia"] > 0

    conn = connect(db_path)
    try:
        assert check_integrity(conn) == ["ok"]
        assert check_foreign_keys(conn) == []

        # Metadados de fonte gravados corretamente
        fonte = conn.execute("SELECT * FROM fonte;").fetchone()
        assert fonte["url"] == ANVISA_CSV_URL
        assert fonte["data_coleta"] == "2026-12-23"
        assert fonte["data_documento"] is not None
        assert fonte["etag"] == '"amostra-etag-real"'
        assert fonte["last_modified"] == "Wed, 23 Dec 2026 10:01:39 GMT"

        # Campos reais mapeados em docs/SOURCES.md presentes
        has_processo = conn.execute(
            "SELECT COUNT(*) FROM registro WHERE numero_processo IS NOT NULL;"
        ).fetchone()[0]
        has_tarja = conn.execute(
            "SELECT COUNT(*) FROM produto WHERE tarja IS NOT NULL;"
        ).fetchone()[0]
        has_ref_texto = conn.execute(
            "SELECT COUNT(*) FROM produto WHERE referencia_texto IS NOT NULL;"
        ).fetchone()[0]
        assert has_processo > 0
        assert has_tarja > 0
        assert has_ref_texto > 0

        # Similares devem SEMPRE manter intercambialidade = 'nao_confirmada'
        sim_confirmados = conn.execute(
            "SELECT COUNT(*) FROM relacao_produto WHERE tipo = 'similar' AND intercambialidade != 'nao_confirmada';"
        ).fetchone()[0]
        assert sim_confirmados == 0

        # Genéricos devem ter intercambialidade = 'confirmada'
        gen_rows = conn.execute(
            "SELECT intercambialidade, referencia_nome_origem FROM relacao_produto WHERE tipo = 'generico';"
        ).fetchall()
        assert len(gen_rows) > 0
        assert all(r["intercambialidade"] == "confirmada" and r["referencia_nome_origem"] for r in gen_rows)
    finally:
        conn.close()
