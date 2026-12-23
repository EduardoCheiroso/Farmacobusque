"""Schemas e migrações versionadas dos cinco bancos SQLite do Farmacobusque."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from src.db.connection import connect
from src.db.fts import ensure_fts_populated
from src.db.paths import get_user_db_paths

Migration = tuple[int, str, str]

REGULATORIO_V1 = """
CREATE TABLE IF NOT EXISTS fonte (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    url TEXT NOT NULL,
    data_documento TEXT,
    data_coleta TEXT NOT NULL,
    etag TEXT,
    last_modified TEXT,
    hash_conteudo TEXT,
    observacoes TEXT
);

CREATE TABLE IF NOT EXISTS principio_ativo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    nome_normalizado TEXT NOT NULL,
    codigo_substancia TEXT,
    codigo_cas TEXT,
    codigo_atc TEXT,
    classe_terapeutica TEXT,
    fonte_id INTEGER NOT NULL,
    FOREIGN KEY (fonte_id) REFERENCES fonte(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS sinonimo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    principio_ativo_id INTEGER NOT NULL,
    termo TEXT NOT NULL,
    termo_normalizado TEXT NOT NULL,
    fonte_id INTEGER NOT NULL,
    FOREIGN KEY (principio_ativo_id) REFERENCES principio_ativo(id) ON DELETE CASCADE,
    FOREIGN KEY (fonte_id) REFERENCES fonte(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS fabricante (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    razao_social TEXT NOT NULL,
    cnpj TEXT,
    fonte_id INTEGER NOT NULL,
    FOREIGN KEY (fonte_id) REFERENCES fonte(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS produto (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    co_seq_produto INTEGER,
    nome_comercial TEXT NOT NULL,
    nome_normalizado TEXT NOT NULL,
    categoria_regulatoria TEXT,
    principio_ativo_id INTEGER,
    principio_ativo_texto TEXT,
    fabricante_id INTEGER,
    classe_terapeutica TEXT,
    codigo_atc TEXT,
    tarja TEXT,
    restricao_uso TEXT,
    restricao_prescricao TEXT,
    restrito_hospital TEXT,
    forma_fisica TEXT,
    referencia_texto TEXT,
    url_bulario TEXT,
    data_bula TEXT,
    fonte_id INTEGER NOT NULL,
    FOREIGN KEY (principio_ativo_id) REFERENCES principio_ativo(id) ON DELETE SET NULL,
    FOREIGN KEY (fabricante_id) REFERENCES fabricante(id) ON DELETE SET NULL,
    FOREIGN KEY (fonte_id) REFERENCES fonte(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS registro (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id INTEGER NOT NULL,
    numero_registro TEXT NOT NULL,
    numero_processo TEXT,
    situacao TEXT,
    data_publicacao TEXT,
    data_vencimento TEXT,
    vencimento_mes_ano TEXT,
    data_cancelamento TEXT,
    tipo_autorizacao TEXT,
    data_ultima_atualizacao TEXT,
    fonte_id INTEGER NOT NULL,
    FOREIGN KEY (produto_id) REFERENCES produto(id) ON DELETE CASCADE,
    FOREIGN KEY (fonte_id) REFERENCES fonte(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS apresentacao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id INTEGER NOT NULL,
    co_seq_apresentacao TEXT,
    descricao TEXT NOT NULL,
    concentracao TEXT,
    forma_fisica TEXT,
    ean TEXT,
    codigo_ggrem TEXT,
    situacao TEXT,
    dispensa_fracionada TEXT,
    tarja TEXT,
    restricao_hospitalar TEXT,
    fonte_id INTEGER NOT NULL,
    FOREIGN KEY (produto_id) REFERENCES produto(id) ON DELETE CASCADE,
    FOREIGN KEY (fonte_id) REFERENCES fonte(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS relacao_produto (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id INTEGER NOT NULL,
    produto_referencia_id INTEGER,
    referencia_nome_origem TEXT,
    tipo TEXT NOT NULL CHECK (tipo IN ('referencia', 'generico', 'similar')),
    intercambialidade TEXT NOT NULL DEFAULT 'nao_confirmada'
        CHECK (intercambialidade IN ('confirmada', 'nao_confirmada')),
    fonte_id INTEGER NOT NULL,
    FOREIGN KEY (produto_id) REFERENCES produto(id) ON DELETE CASCADE,
    FOREIGN KEY (produto_referencia_id) REFERENCES produto(id) ON DELETE SET NULL,
    FOREIGN KEY (fonte_id) REFERENCES fonte(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_principio_ativo_nome_norm ON principio_ativo(nome_normalizado);
CREATE INDEX IF NOT EXISTS idx_principio_ativo_atc ON principio_ativo(codigo_atc);
CREATE INDEX IF NOT EXISTS idx_sinonimo_pa ON sinonimo(principio_ativo_id);
CREATE INDEX IF NOT EXISTS idx_sinonimo_termo_norm ON sinonimo(termo_normalizado);
CREATE INDEX IF NOT EXISTS idx_fabricante_cnpj ON fabricante(cnpj);
CREATE INDEX IF NOT EXISTS idx_produto_nome_norm ON produto(nome_normalizado);
CREATE INDEX IF NOT EXISTS idx_produto_pa ON produto(principio_ativo_id);
CREATE INDEX IF NOT EXISTS idx_produto_fab ON produto(fabricante_id);
CREATE INDEX IF NOT EXISTS idx_produto_atc ON produto(codigo_atc);
CREATE INDEX IF NOT EXISTS idx_produto_co_seq ON produto(co_seq_produto);
CREATE INDEX IF NOT EXISTS idx_registro_produto ON registro(produto_id);
CREATE INDEX IF NOT EXISTS idx_registro_numero ON registro(numero_registro);
CREATE INDEX IF NOT EXISTS idx_registro_processo ON registro(numero_processo);
CREATE INDEX IF NOT EXISTS idx_apresentacao_produto ON apresentacao(produto_id);
CREATE INDEX IF NOT EXISTS idx_apresentacao_ean ON apresentacao(ean);
CREATE INDEX IF NOT EXISTS idx_relacao_produto_id ON relacao_produto(produto_id);
CREATE INDEX IF NOT EXISTS idx_relacao_ref_id ON relacao_produto(produto_referencia_id);
CREATE INDEX IF NOT EXISTS idx_relacao_tipo ON relacao_produto(tipo);
"""

CONTEUDO_V1 = """
CREATE TABLE IF NOT EXISTS fonte (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    url TEXT NOT NULL,
    data_documento TEXT,
    data_coleta TEXT NOT NULL,
    licenca TEXT,
    observacoes TEXT
);

CREATE TABLE IF NOT EXISTS secao_bula (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id INTEGER NOT NULL,
    numero_registro TEXT,
    tipo_bula TEXT NOT NULL CHECK (tipo_bula IN ('paciente', 'profissional')),
    secao TEXT NOT NULL CHECK (lower(secao) NOT LIKE '%posologia%'),
    conteudo TEXT NOT NULL,
    hash_conteudo TEXT,
    data_bula TEXT,
    rotulo_origem TEXT NOT NULL DEFAULT 'Extraído automaticamente da bula',
    fonte_id INTEGER NOT NULL,
    FOREIGN KEY (fonte_id) REFERENCES fonte(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS artigo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    principio_ativo_id INTEGER,
    produto_id INTEGER,
    base_origem TEXT NOT NULL CHECK (base_origem IN ('pubmed', 'scielo', 'outra')),
    identificador_externo TEXT NOT NULL,
    doi TEXT,
    titulo TEXT NOT NULL,
    autores TEXT,
    periodico TEXT,
    ano_publicacao INTEGER,
    data_publicacao TEXT,
    idioma TEXT,
    resumo TEXT,
    licenca TEXT,
    url_artigo TEXT NOT NULL,
    rotulo_origem TEXT NOT NULL DEFAULT 'Estudado na literatura',
    fonte_id INTEGER NOT NULL,
    FOREIGN KEY (fonte_id) REFERENCES fonte(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS condicao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    nome_normalizado TEXT NOT NULL UNIQUE,
    codigo_cid TEXT,
    descricao TEXT,
    fonte_id INTEGER NOT NULL,
    FOREIGN KEY (fonte_id) REFERENCES fonte(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS associacao_condicao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    condicao_id INTEGER NOT NULL,
    principio_ativo_id INTEGER,
    produto_id INTEGER,
    artigo_id INTEGER,
    secao_bula_id INTEGER,
    tipo_evidencia TEXT NOT NULL CHECK (tipo_evidencia IN ('indicacao_bula', 'estudado_literatura')),
    rotulo_exibicao TEXT NOT NULL CHECK (rotulo_exibicao IN ('Indicação em bula', 'Estudado na literatura')),
    trecho_referencia TEXT,
    fonte_id INTEGER NOT NULL,
    FOREIGN KEY (condicao_id) REFERENCES condicao(id) ON DELETE CASCADE,
    FOREIGN KEY (artigo_id) REFERENCES artigo(id) ON DELETE SET NULL,
    FOREIGN KEY (secao_bula_id) REFERENCES secao_bula(id) ON DELETE SET NULL,
    FOREIGN KEY (fonte_id) REFERENCES fonte(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_secao_bula_produto ON secao_bula(produto_id);
CREATE INDEX IF NOT EXISTS idx_secao_bula_registro ON secao_bula(numero_registro);
CREATE INDEX IF NOT EXISTS idx_secao_bula_secao ON secao_bula(secao);
CREATE INDEX IF NOT EXISTS idx_artigo_pa ON artigo(principio_ativo_id);
CREATE INDEX IF NOT EXISTS idx_artigo_produto ON artigo(produto_id);
CREATE INDEX IF NOT EXISTS idx_artigo_base_ext ON artigo(base_origem, identificador_externo);
CREATE INDEX IF NOT EXISTS idx_condicao_nome_norm ON condicao(nome_normalizado);
CREATE INDEX IF NOT EXISTS idx_assoc_condicao ON associacao_condicao(condicao_id);
CREATE INDEX IF NOT EXISTS idx_assoc_pa ON associacao_condicao(principio_ativo_id);
CREATE INDEX IF NOT EXISTS idx_assoc_produto ON associacao_condicao(produto_id);
CREATE INDEX IF NOT EXISTS idx_assoc_tipo ON associacao_condicao(tipo_evidencia);
"""

BIBLIOTECA_V1 = """
CREATE TABLE IF NOT EXISTS favorito (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo_item TEXT NOT NULL CHECK (tipo_item IN ('principio_ativo', 'produto', 'artigo')),
    item_id INTEGER NOT NULL,
    rotulo_snapshot TEXT,
    criado_em TEXT NOT NULL,
    UNIQUE (tipo_item, item_id)
);

CREATE TABLE IF NOT EXISTS colecao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL UNIQUE,
    descricao TEXT,
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS colecao_item (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    colecao_id INTEGER NOT NULL,
    tipo_item TEXT NOT NULL CHECK (tipo_item IN ('principio_ativo', 'produto', 'artigo')),
    item_id INTEGER NOT NULL,
    ordem INTEGER NOT NULL DEFAULT 0,
    adicionado_em TEXT NOT NULL,
    UNIQUE (colecao_id, tipo_item, item_id),
    FOREIGN KEY (colecao_id) REFERENCES colecao(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS configuracao (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_favorito_tipo_item ON favorito(tipo_item, item_id);
CREATE INDEX IF NOT EXISTS idx_colecao_item_colecao ON colecao_item(colecao_id);
CREATE INDEX IF NOT EXISTS idx_colecao_item_ref ON colecao_item(tipo_item, item_id);
"""

NOTAS_V1 = """
CREATE TABLE IF NOT EXISTS nota (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo_registro TEXT NOT NULL CHECK (tipo_registro IN ('principio_ativo', 'produto', 'artigo', 'condicao', 'geral')),
    registro_id INTEGER NOT NULL,
    titulo TEXT,
    conteudo TEXT NOT NULL,
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_nota_ref ON nota(tipo_registro, registro_id);
"""

CORRECOES_V1 = """
CREATE TABLE IF NOT EXISTS correcao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo_registro TEXT NOT NULL,
    registro_id INTEGER NOT NULL,
    campo TEXT NOT NULL,
    hash_valor_original TEXT NOT NULL,
    valor_original TEXT NOT NULL,
    valor_corrigido TEXT NOT NULL,
    data TEXT NOT NULL,
    autor_apelido TEXT NOT NULL,
    origem TEXT NOT NULL CHECK (origem IN ('propria', 'importada')),
    status TEXT NOT NULL DEFAULT 'ativa' CHECK (status IN ('ativa', 'ignorada'))
);

CREATE INDEX IF NOT EXISTS idx_correcao_ref ON correcao(tipo_registro, registro_id, campo);
CREATE INDEX IF NOT EXISTS idx_correcao_origem_status ON correcao(origem, status);
"""

REGULATORIO_V2 = """
CREATE VIRTUAL TABLE IF NOT EXISTS produto_fts USING fts5(
    produto_id UNINDEXED,
    nome_comercial,
    principio_ativo,
    sinonimos,
    fabricante,
    numero_registro,
    tokenize='unicode61 remove_diacritics 2'
);
"""

MIGRATIONS: dict[str, list[Migration]] = {
    "regulatorio": [
        (1, "Schema inicial regulatorio.db", REGULATORIO_V1),
        (2, "Indice FTS5 produto_fts em regulatorio.db", REGULATORIO_V2),
    ],
    "conteudo": [(1, "Schema inicial conteudo.db", CONTEUDO_V1)],
    "biblioteca": [(1, "Schema inicial biblioteca.db", BIBLIOTECA_V1)],
    "notas": [(1, "Schema inicial notas.db", NOTAS_V1)],
    "correcoes": [(1, "Schema inicial correcoes.db", CORRECOES_V1)],
}


def _ensure_migrations_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            description TEXT NOT NULL,
            applied_at TEXT NOT NULL
        );
        """
    )


def get_schema_version(conn: sqlite3.Connection) -> int:
    """Retorna a maior versão de migração aplicada no banco (0 se nenhuma)."""
    _ensure_migrations_table(conn)
    row = conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations;").fetchone()
    return int(row[0])


def migrate_connection(conn: sqlite3.Connection, db_kind: str) -> int:
    """Aplica todas as migrações pendentes para o tipo de banco informado."""
    if db_kind not in MIGRATIONS:
        raise ValueError(f"Tipo de banco desconhecido: {db_kind}")

    conn.execute("PRAGMA foreign_keys = ON;")
    _ensure_migrations_table(conn)
    current = get_schema_version(conn)

    for version, description, sql in MIGRATIONS[db_kind]:
        if version <= current:
            continue
        now_iso = datetime.now(timezone.utc).isoformat()
        with conn:
            conn.executescript(sql)
            conn.execute("PRAGMA foreign_keys = ON;")
            if db_kind == "regulatorio" and version == 2:
                ensure_fts_populated(conn)
            conn.execute(
                "INSERT INTO schema_migrations (version, description, applied_at) VALUES (?, ?, ?);",
                (version, description, now_iso),
            )
        current = version

    return current


def init_database(db_path: Path, db_kind: str) -> int:
    """Cria (se não existir) e migra um banco SQLite específico."""
    conn = connect(db_path)
    try:
        return migrate_connection(conn, db_kind)
    finally:
        conn.close()


def ensure_user_databases(override_dir: Path | None = None) -> dict[str, Path]:
    """Cria/migra automaticamente biblioteca.db, notas.db e correcoes.db (Regras 13 e 16)."""
    paths = get_user_db_paths(override_dir=override_dir)
    for db_kind, db_path in paths.items():
        init_database(db_path, db_kind)
    return paths
