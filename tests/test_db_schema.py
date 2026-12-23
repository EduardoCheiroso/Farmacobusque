"""Testes do schema SQLite, migrações e integridade dos cinco bancos (Etapa 3).

Todos os dados inseridos nestes testes são claramente marcados como [FICTÍCIO]
(Regra 11) e criados exclusivamente em diretório temporário (tmp_path).
"""

from __future__ import annotations

import hashlib
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.db import (  # noqa: E402
    APP_DIR_NAME,
    check_foreign_keys,
    check_integrity,
    connect,
    ensure_user_databases,
    get_bundled_data_dir,
    get_schema_version,
    get_user_data_dir,
    init_database,
)

FICTITIOUS_URL_ANVISA = "https://ficticio.example.invalid/anvisa/ta_consulta_medicamentos.csv"
FICTITIOUS_URL_BULA = "https://ficticio.example.invalid/anvisa/bulario/produto-001"
FICTITIOUS_URL_PUBMED = "https://ficticio.example.invalid/pubmed/99999999/"
FICTITIOUS_DATE = "2026-12-23"


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_user_data_dir_windows_and_linux(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Garante compatibilidade de caminhos Windows (%APPDATA%) e Linux (~/.local/share)."""
    win_base = tmp_path / "roaming_ficticio"
    monkeypatch.setenv("APPDATA", str(win_base))
    assert get_user_data_dir(platform_name="win32") == win_base / APP_DIR_NAME

    linux_base = tmp_path / "xdg_ficticio"
    monkeypatch.setenv("XDG_DATA_HOME", str(linux_base))
    assert get_user_data_dir(platform_name="linux") == linux_base / APP_DIR_NAME


def test_bundled_data_dir_pyinstaller(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Garante resolução de data/ tanto em código-fonte quanto em PyInstaller (_MEIPASS)."""
    assert get_bundled_data_dir().name == "data"

    fake_meipass = tmp_path / "meipass_ficticio"
    monkeypatch.setattr(sys, "_MEIPASS", str(fake_meipass), raising=False)
    assert get_bundled_data_dir() == fake_meipass / "data"


def test_ensure_user_databases_creates_three_files_idempotently(tmp_path: Path) -> None:
    """Os três bancos do usuário são criados automaticamente na primeira execução."""
    user_dir = tmp_path / "usuario_ficticio"
    paths = ensure_user_databases(override_dir=user_dir)

    assert set(paths.keys()) == {"biblioteca", "notas", "correcoes"}
    for db_kind, db_path in paths.items():
        assert db_path.exists(), f"{db_kind}.db não foi criado"
        assert db_path.parent == user_dir
        conn = connect(db_path)
        try:
            assert get_schema_version(conn) == 1
            assert check_integrity(conn) == ["ok"]
            assert check_foreign_keys(conn) == []
        finally:
            conn.close()

    # Reexecução deve ser idempotente
    paths_again = ensure_user_databases(override_dir=user_dir)
    assert paths_again == paths


def test_twenty_fictitious_records_integrity_and_foreign_keys(tmp_path: Path) -> None:
    """Insere 20 registros [FICTÍCIO] nos 5 bancos e valida integridade e chaves estrangeiras."""
    core_dir = tmp_path / "data"
    user_dir = tmp_path / "user"

    reg_path = core_dir / "regulatorio.db"
    cont_path = core_dir / "conteudo.db"
    assert init_database(reg_path, "regulatorio") == 1
    assert init_database(cont_path, "conteudo") == 1
    user_paths = ensure_user_databases(override_dir=user_dir)

    total_fictitious_records = 0

    # --- 1. regulatorio.db (10 registros fictícios + 1 registro de fonte) ---
    with connect(reg_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO fonte (nome, url, data_documento, data_coleta, etag, last_modified, observacoes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "[FICTÍCIO] ANVISA TA_CONSULTA_MEDICAMENTOS",
                FICTITIOUS_URL_ANVISA,
                FICTITIOUS_DATE,
                FICTITIOUS_DATE,
                '"ficticio-etag-001"',
                "Wed, 23 Dec 2026 10:01:39 GMT",
                "Dados fictícios para teste automatizado da Etapa 3",
            ),
        )
        fonte_reg_id = cur.lastrowid

        # 1) principio_ativo
        pa_id = conn.execute(
            """
            INSERT INTO principio_ativo
                (nome, nome_normalizado, codigo_substancia, codigo_cas, codigo_atc, classe_terapeutica, fonte_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "[FICTÍCIO] Substância Alfa",
                "ficticio substancia alfa",
                "FICT-SUB-001",
                "00000-00-0",
                "N02BE01",
                "[FICTÍCIO] ANALGESICOS NAO NARCOTICOS",
                fonte_reg_id,
            ),
        ).lastrowid
        total_fictitious_records += 1

        # 2) sinonimo
        conn.execute(
            """
            INSERT INTO sinonimo (principio_ativo_id, termo, termo_normalizado, fonte_id)
            VALUES (?, ?, ?, ?)
            """,
            (pa_id, "[FICTÍCIO] Alfa-Sinônimo", "ficticio alfa sinonimo", fonte_reg_id),
        )
        total_fictitious_records += 1

        # 3) fabricante
        fab_id = conn.execute(
            """
            INSERT INTO fabricante (razao_social, cnpj, fonte_id)
            VALUES (?, ?, ?)
            """,
            ("[FICTÍCIO] Laboratório Exemplo S.A.", "00000000000100", fonte_reg_id),
        ).lastrowid
        total_fictitious_records += 1

        # 4, 5, 6) produto (referência, genérico, similar)
        prod_ref_id = conn.execute(
            """
            INSERT INTO produto (
                co_seq_produto, nome_comercial, nome_normalizado, categoria_regulatoria,
                principio_ativo_id, principio_ativo_texto, fabricante_id, classe_terapeutica,
                codigo_atc, tarja, restricao_uso, restricao_prescricao, restrito_hospital,
                forma_fisica, referencia_texto, url_bulario, data_bula, fonte_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                900001,
                "[FICTÍCIO] RefAlfa",
                "ficticio refalfa",
                "Novo",
                pa_id,
                "[FICTÍCIO] Substância Alfa",
                fab_id,
                "[FICTÍCIO] ANALGESICOS NAO NARCOTICOS",
                "N02BE01",
                "Venda sob prescrição médica",
                "Adulto",
                "Receita branca simples",
                "Não",
                "Comprimido revestido",
                None,
                FICTITIOUS_URL_BULA,
                FICTITIOUS_DATE,
                fonte_reg_id,
            ),
        ).lastrowid
        total_fictitious_records += 1

        prod_gen_id = conn.execute(
            """
            INSERT INTO produto (
                co_seq_produto, nome_comercial, nome_normalizado, categoria_regulatoria,
                principio_ativo_id, principio_ativo_texto, fabricante_id, classe_terapeutica,
                codigo_atc, tarja, referencia_texto, url_bulario, data_bula, fonte_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                900002,
                "[FICTÍCIO] GenAlfa",
                "ficticio genalfa",
                "Genérico",
                pa_id,
                "[FICTÍCIO] Substância Alfa",
                fab_id,
                "[FICTÍCIO] ANALGESICOS NAO NARCOTICOS",
                "N02BE01",
                "Venda sob prescrição médica",
                "[FICTÍCIO] RefAlfa",
                FICTITIOUS_URL_BULA,
                FICTITIOUS_DATE,
                fonte_reg_id,
            ),
        ).lastrowid
        total_fictitious_records += 1

        prod_sim_id = conn.execute(
            """
            INSERT INTO produto (
                co_seq_produto, nome_comercial, nome_normalizado, categoria_regulatoria,
                principio_ativo_id, principio_ativo_texto, fabricante_id, classe_terapeutica,
                codigo_atc, tarja, referencia_texto, url_bulario, data_bula, fonte_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                900003,
                "[FICTÍCIO] SimAlfa",
                "ficticio simalfa",
                "Similar",
                pa_id,
                "[FICTÍCIO] Substância Alfa",
                fab_id,
                "[FICTÍCIO] ANALGESICOS NAO NARCOTICOS",
                "N02BE01",
                "Venda sob prescrição médica",
                "[FICTÍCIO] RefAlfa",
                FICTITIOUS_URL_BULA,
                FICTITIOUS_DATE,
                fonte_reg_id,
            ),
        ).lastrowid
        total_fictitious_records += 1

        # 7) registro
        conn.execute(
            """
            INSERT INTO registro (
                produto_id, numero_registro, numero_processo, situacao,
                data_publicacao, data_vencimento, vencimento_mes_ano,
                tipo_autorizacao, data_ultima_atualizacao, fonte_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                prod_ref_id,
                "FICT-100000001",
                "25351000000000001",
                "Ativo",
                "2026-01-10",
                "2036-01-10",
                "012036",
                "REGISTRADO",
                FICTITIOUS_DATE,
                fonte_reg_id,
            ),
        )
        total_fictitious_records += 1

        # 8) apresentacao
        conn.execute(
            """
            INSERT INTO apresentacao (
                produto_id, co_seq_apresentacao, descricao, concentracao,
                forma_fisica, ean, codigo_ggrem, situacao, dispensa_fracionada,
                tarja, restricao_hospitalar, fonte_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                prod_ref_id,
                "FICT-APR-01",
                "[FICTÍCIO] 500 MG COM REV CT BL AL PLAS X 20",
                "500 mg",
                "Comprimido revestido",
                "0000000000001",
                "000000000000001",
                "DE",
                "N",
                "Tarja Vermelha",
                "Não",
                fonte_reg_id,
            ),
        )
        total_fictitious_records += 1

        # 9, 10) relacao_produto (genérico e similar)
        conn.execute(
            """
            INSERT INTO relacao_produto
                (produto_id, produto_referencia_id, referencia_nome_origem, tipo, intercambialidade, fonte_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (prod_gen_id, prod_ref_id, "[FICTÍCIO] RefAlfa", "generico", "confirmada", fonte_reg_id),
        )
        total_fictitious_records += 1

        conn.execute(
            """
            INSERT INTO relacao_produto
                (produto_id, produto_referencia_id, referencia_nome_origem, tipo, intercambialidade, fonte_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (prod_sim_id, prod_ref_id, "[FICTÍCIO] RefAlfa", "similar", "nao_confirmada", fonte_reg_id),
        )
        total_fictitious_records += 1

    # --- 2. conteudo.db (4 registros fictícios + 2 fontes) ---
    with connect(cont_path) as conn:
        fonte_bula_id = conn.execute(
            """
            INSERT INTO fonte (nome, url, data_documento, data_coleta, licenca, observacoes)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "[FICTÍCIO] Bulário Eletrônico ANVISA",
                FICTITIOUS_URL_BULA,
                FICTITIOUS_DATE,
                FICTITIOUS_DATE,
                "Uso informativo com citação da fonte (RDC 47/2009)",
                "Fonte fictícia de teste",
            ),
        ).lastrowid

        fonte_pubmed_id = conn.execute(
            """
            INSERT INTO fonte (nome, url, data_documento, data_coleta, licenca, observacoes)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "[FICTÍCIO] PubMed E-utilities",
                FICTITIOUS_URL_PUBMED,
                FICTITIOUS_DATE,
                FICTITIOUS_DATE,
                "Metadados bibliográficos",
                "Fonte fictícia de teste",
            ),
        ).lastrowid

        # 11) secao_bula
        texto_bula = "[FICTÍCIO] Indicado para alívio sintomático de dor leve a moderada."
        secao_id = conn.execute(
            """
            INSERT INTO secao_bula (
                produto_id, numero_registro, tipo_bula, secao, conteudo,
                hash_conteudo, data_bula, fonte_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                prod_ref_id,
                "FICT-100000001",
                "profissional",
                "indicacoes",
                texto_bula,
                _sha256(texto_bula),
                FICTITIOUS_DATE,
                fonte_bula_id,
            ),
        ).lastrowid
        total_fictitious_records += 1

        # 12) artigo
        artigo_id = conn.execute(
            """
            INSERT INTO artigo (
                principio_ativo_id, produto_id, base_origem, identificador_externo, doi,
                titulo, autores, periodico, ano_publicacao, data_publicacao,
                idioma, resumo, licenca, url_artigo, fonte_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pa_id,
                prod_ref_id,
                "pubmed",
                "FICT-PMID-99999999",
                "10.0000/ficticio.2026.001",
                "[FICTÍCIO] Revisão clínica sobre Substância Alfa",
                "Autor Fictício A; Autor Fictício B",
                "[FICTÍCIO] Journal of Testing",
                2026,
                FICTITIOUS_DATE,
                "pt",
                None,
                "Metadados públicos",
                FICTITIOUS_URL_PUBMED,
                fonte_pubmed_id,
            ),
        ).lastrowid
        total_fictitious_records += 1

        # 13) condicao
        cond_id = conn.execute(
            """
            INSERT INTO condicao (nome, nome_normalizado, codigo_cid, descricao, fonte_id)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "[FICTÍCIO] Cefaleia de Teste",
                "ficticio cefaleia de teste",
                "R51",
                "[FICTÍCIO] Condição clínica fictícia para validação de schema.",
                fonte_bula_id,
            ),
        ).lastrowid
        total_fictitious_records += 1

        # 14) associacao_condicao
        conn.execute(
            """
            INSERT INTO associacao_condicao (
                condicao_id, principio_ativo_id, produto_id, artigo_id, secao_bula_id,
                tipo_evidencia, rotulo_exibicao, trecho_referencia, fonte_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cond_id,
                pa_id,
                prod_ref_id,
                artigo_id,
                secao_id,
                "indicacao_bula",
                "Indicação em bula",
                "[FICTÍCIO] Trecho de indicação fictícia.",
                fonte_bula_id,
            ),
        )
        total_fictitious_records += 1

    # --- 3. biblioteca.db (4 registros fictícios) ---
    with connect(user_paths["biblioteca"]) as conn:
        # 15) favorito
        conn.execute(
            """
            INSERT INTO favorito (tipo_item, item_id, rotulo_snapshot, criado_em)
            VALUES (?, ?, ?, ?)
            """,
            ("produto", prod_ref_id, "[FICTÍCIO] RefAlfa", FICTITIOUS_DATE),
        )
        total_fictitious_records += 1

        # 16) colecao
        col_id = conn.execute(
            """
            INSERT INTO colecao (nome, descricao, criado_em, atualizado_em)
            VALUES (?, ?, ?, ?)
            """,
            (
                "[FICTÍCIO] Coleção Clínica",
                "[FICTÍCIO] Lista de teste do usuário",
                FICTITIOUS_DATE,
                FICTITIOUS_DATE,
            ),
        ).lastrowid
        total_fictitious_records += 1

        # 17) colecao_item
        conn.execute(
            """
            INSERT INTO colecao_item (colecao_id, tipo_item, item_id, ordem, adicionado_em)
            VALUES (?, ?, ?, ?, ?)
            """,
            (col_id, "produto", prod_ref_id, 1, FICTITIOUS_DATE),
        )
        total_fictitious_records += 1

        # 18) configuracao
        conn.execute(
            """
            INSERT INTO configuracao (chave, valor, atualizado_em)
            VALUES (?, ?, ?)
            """,
            ("ficticio_tema", "claro", FICTITIOUS_DATE),
        )
        total_fictitious_records += 1

    # --- 4. notas.db (1 registro fictício) ---
    with connect(user_paths["notas"]) as conn:
        # 19) nota
        conn.execute(
            """
            INSERT INTO nota (tipo_registro, registro_id, titulo, conteudo, criado_em, atualizado_em)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "produto",
                prod_ref_id,
                "[FICTÍCIO] Observação de estudo",
                "[FICTÍCIO] Conferir bula oficial antes de qualquer decisão clínica.",
                FICTITIOUS_DATE,
                FICTITIOUS_DATE,
            ),
        )
        total_fictitious_records += 1

    # --- 5. correcoes.db (1 registro fictício) ---
    with connect(user_paths["correcoes"]) as conn:
        # 20) correcao
        valor_orig = "[FICTÍCIO] Texto original extraído da bula"
        conn.execute(
            """
            INSERT INTO correcao (
                tipo_registro, registro_id, campo, hash_valor_original,
                valor_original, valor_corrigido, data, autor_apelido, origem, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "secao_bula",
                secao_id,
                "conteudo",
                _sha256(valor_orig),
                valor_orig,
                "[FICTÍCIO] Texto revisado localmente pelo usuário",
                FICTITIOUS_DATE,
                "usuario_ficticio",
                "propria",
                "ativa",
            ),
        )
        total_fictitious_records += 1

    assert total_fictitious_records == 20

    # Validação de PRAGMA integrity_check e PRAGMA foreign_key_check em todos os 5 bancos
    all_dbs = [reg_path, cont_path, user_paths["biblioteca"], user_paths["notas"], user_paths["correcoes"]]
    for db_path in all_dbs:
        conn = connect(db_path)
        try:
            assert check_integrity(conn) == ["ok"], f"Falha de integridade em {db_path.name}"
            assert check_foreign_keys(conn) == [], f"Falha de FK em {db_path.name}"
        finally:
            conn.close()


def test_schema_constraints_enforced(tmp_path: Path) -> None:
    """Garante bloqueio de FK inválida, posologia em secao_bula e enums inválidos."""
    reg_path = tmp_path / "regulatorio.db"
    cont_path = tmp_path / "conteudo.db"
    corr_path = tmp_path / "correcoes.db"

    init_database(reg_path, "regulatorio")
    init_database(cont_path, "conteudo")
    init_database(corr_path, "correcoes")

    # FK de fonte_id obrigatória
    with connect(reg_path) as conn:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO principio_ativo (nome, nome_normalizado, fonte_id) VALUES (?, ?, ?)",
                ("[FICTÍCIO] Sem Fonte", "ficticio sem fonte", 9999),
            )

    # Regra 12: não permitir seção de posologia em secao_bula
    with connect(cont_path) as conn:
        fonte_id = conn.execute(
            "INSERT INTO fonte (nome, url, data_coleta) VALUES (?, ?, ?)",
            ("[FICTÍCIO] Fonte", FICTITIOUS_URL_BULA, FICTITIOUS_DATE),
        ).lastrowid
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO secao_bula (produto_id, tipo_bula, secao, conteudo, fonte_id)
                VALUES (?, ?, ?, ?, ?)
                """,
                (1, "profissional", "Posologia e modo de usar", "[FICTÍCIO] bloqueado", fonte_id),
            )

    # Enum de origem/status em correcao
    with connect(corr_path) as conn:
        conn.execute(
            """
            INSERT INTO correcao (
                tipo_registro, registro_id, campo, hash_valor_original,
                valor_original, valor_corrigido, data, autor_apelido, origem, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("produto", 1, "tarja", _sha256("a"), "a", "b", FICTITIOUS_DATE, "colega_ficticio", "importada", "ignorada"),
        )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO correcao (
                    tipo_registro, registro_id, campo, hash_valor_original,
                    valor_original, valor_corrigido, data, autor_apelido, origem, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                ("produto", 1, "tarja", _sha256("a"), "a", "b", FICTITIOUS_DATE, "colega_ficticio", "desconhecida", "ativa"),
            )
