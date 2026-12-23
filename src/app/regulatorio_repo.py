"""Consultas leves sob demanda em regulatorio.db para a interface (Etapa 6)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from src.db.connection import connect
from src.pipeline.anvisa.normalize import normalize_key

MAX_SEARCH_RESULTS = 50


@dataclass(frozen=True)
class SearchItem:
    """Item resumido exibido na lista de resultados."""

    produto_id: int
    nome_comercial: str
    principio_ativo: str
    categoria_regulatoria: str
    fabricante: str
    situacao: str
    numero_registro: str


@dataclass(frozen=True)
class ProductRelation:
    """Relação regulatória entre produtos (referência/genérico/similar)."""

    tipo: str
    intercambialidade: str
    nome_relacionado: str
    direcao: str  # 'aponta_para' ou 'referenciado_por'


@dataclass(frozen=True)
class ProductDetail:
    """Ficha detalhada de um medicamento obtida de regulatorio.db."""

    produto_id: int
    nome_comercial: str
    principio_ativo: str
    categoria_regulatoria: str
    fabricante: str
    cnpj: str
    numero_registro: str
    numero_processo: str
    situacao: str
    data_publicacao: str
    vencimento_mes_ano: str
    tarja: str
    codigo_atc: str
    restricao_uso: str
    forma_fisica: str
    referencia_texto: str
    url_bulario: str
    data_bula: str
    url_fonte: str
    data_documento: str
    data_coleta: str
    apresentacoes: list[str] = field(default_factory=list)
    relacoes: list[ProductRelation] = field(default_factory=list)


def _or_not_found(value: str | None) -> str:
    if value is None:
        return "não encontrado"
    cleaned = str(value).strip()
    return cleaned if cleaned else "não encontrado"


def search_products(db_path: Path, query: str, limit: int = MAX_SEARCH_RESULTS) -> list[SearchItem]:
    """Busca simples com LIKE em regulatorio.db, sempre limitada a no máximo 50 itens."""
    if not db_path.exists():
        return []

    effective_limit = max(1, min(int(limit), MAX_SEARCH_RESULTS))
    raw_query = (query or "").strip()
    norm_query = normalize_key(raw_query)

    conn = connect(db_path)
    try:
        if not raw_query:
            rows = conn.execute(
                """
                SELECT
                    p.id AS produto_id,
                    p.nome_comercial,
                    p.principio_ativo_texto,
                    p.categoria_regulatoria,
                    f.razao_social AS fabricante,
                    r.situacao,
                    r.numero_registro
                FROM produto p
                LEFT JOIN fabricante f ON f.id = p.fabricante_id
                LEFT JOIN registro r ON r.produto_id = p.id
                ORDER BY p.nome_normalizado
                LIMIT ?;
                """,
                (effective_limit,),
            ).fetchall()
        else:
            like_norm = f"%{norm_query}%"
            like_raw = f"%{raw_query}%"
            rows = conn.execute(
                """
                SELECT
                    p.id AS produto_id,
                    p.nome_comercial,
                    p.principio_ativo_texto,
                    p.categoria_regulatoria,
                    f.razao_social AS fabricante,
                    r.situacao,
                    r.numero_registro
                FROM produto p
                LEFT JOIN fabricante f ON f.id = p.fabricante_id
                LEFT JOIN registro r ON r.produto_id = p.id
                WHERE p.nome_normalizado LIKE ?
                   OR lower(COALESCE(p.principio_ativo_texto, '')) LIKE ?
                   OR COALESCE(r.numero_registro, '') LIKE ?
                ORDER BY
                    CASE WHEN p.nome_normalizado = ? THEN 0
                         WHEN p.nome_normalizado LIKE ? THEN 1
                         ELSE 2 END,
                    CASE WHEN lower(COALESCE(r.situacao, '')) = 'ativo' THEN 0 ELSE 1 END,
                    p.nome_normalizado
                LIMIT ?;
                """,
                (like_norm, like_raw.lower(), like_raw, norm_query, f"{norm_query}%", effective_limit),
            ).fetchall()
    except sqlite3.Error:
        return []
    finally:
        conn.close()

    return [
        SearchItem(
            produto_id=int(r["produto_id"]),
            nome_comercial=_or_not_found(r["nome_comercial"]),
            principio_ativo=_or_not_found(r["principio_ativo_texto"]),
            categoria_regulatoria=_or_not_found(r["categoria_regulatoria"]),
            fabricante=_or_not_found(r["fabricante"]),
            situacao=_or_not_found(r["situacao"]),
            numero_registro=_or_not_found(r["numero_registro"]),
        )
        for r in rows
    ]


def get_product_detail(db_path: Path, produto_id: int) -> ProductDetail | None:
    """Carrega todos os campos disponíveis em regulatorio.db para um produto."""
    if not db_path.exists():
        return None

    conn = connect(db_path)
    try:
        row = conn.execute(
            """
            SELECT
                p.*,
                fab.razao_social AS fab_razao,
                fab.cnpj AS fab_cnpj,
                reg.numero_registro,
                reg.numero_processo,
                reg.situacao AS reg_situacao,
                reg.data_publicacao AS reg_data_pub,
                reg.vencimento_mes_ano AS reg_venc_mes_ano,
                ft.url AS fonte_url,
                ft.data_documento AS fonte_data_doc,
                ft.data_coleta AS fonte_data_coleta
            FROM produto p
            LEFT JOIN fabricante fab ON fab.id = p.fabricante_id
            LEFT JOIN registro reg ON reg.produto_id = p.id
            LEFT JOIN fonte ft ON ft.id = p.fonte_id
            WHERE p.id = ?
            LIMIT 1;
            """,
            (produto_id,),
        ).fetchone()
        if row is None:
            return None

        ap_rows = conn.execute(
            "SELECT descricao FROM apresentacao WHERE produto_id = ? LIMIT 20;",
            (produto_id,),
        ).fetchall()
        apresentacoes = [r["descricao"] for r in ap_rows if r["descricao"]]

        # Relações saindo deste produto (ex.: este genérico/similar aponta para uma referência)
        rel_out = conn.execute(
            """
            SELECT
                rp.tipo,
                rp.intercambialidade,
                COALESCE(pref.nome_comercial, rp.referencia_nome_origem) AS nome_alvo
            FROM relacao_produto rp
            LEFT JOIN produto pref ON pref.id = rp.produto_referencia_id
            WHERE rp.produto_id = ?
            LIMIT 50;
            """,
            (produto_id,),
        ).fetchall()

        # Relações chegando neste produto (quando ele é referência de genéricos/similares)
        rel_in = conn.execute(
            """
            SELECT
                rp.tipo,
                rp.intercambialidade,
                pchild.nome_comercial AS nome_filho
            FROM relacao_produto rp
            JOIN produto pchild ON pchild.id = rp.produto_id
            WHERE rp.produto_referencia_id = ? AND rp.produto_id != ?
            ORDER BY rp.tipo, pchild.nome_normalizado
            LIMIT 50;
            """,
            (produto_id, produto_id),
        ).fetchall()
    except sqlite3.Error:
        return None
    finally:
        conn.close()

    relacoes: list[ProductRelation] = [
        ProductRelation(
            tipo=r["tipo"],
            intercambialidade=r["intercambialidade"],
            nome_relacionado=_or_not_found(r["nome_alvo"]),
            direcao="aponta_para",
        )
        for r in rel_out
    ]
    relacoes.extend(
        ProductRelation(
            tipo=r["tipo"],
            intercambialidade=r["intercambialidade"],
            nome_relacionado=_or_not_found(r["nome_filho"]),
            direcao="referenciado_por",
        )
        for r in rel_in
    )

    return ProductDetail(
        produto_id=int(row["id"]),
        nome_comercial=_or_not_found(row["nome_comercial"]),
        principio_ativo=_or_not_found(row["principio_ativo_texto"]),
        categoria_regulatoria=_or_not_found(row["categoria_regulatoria"]),
        fabricante=_or_not_found(row["fab_razao"]),
        cnpj=_or_not_found(row["fab_cnpj"]),
        numero_registro=_or_not_found(row["numero_registro"]),
        numero_processo=_or_not_found(row["numero_processo"]),
        situacao=_or_not_found(row["reg_situacao"]),
        data_publicacao=_or_not_found(row["reg_data_pub"]),
        vencimento_mes_ano=_or_not_found(row["reg_venc_mes_ano"]),
        tarja=_or_not_found(row["tarja"]),
        codigo_atc=_or_not_found(row["codigo_atc"]),
        restricao_uso=_or_not_found(row["restricao_uso"]),
        forma_fisica=_or_not_found(row["forma_fisica"]),
        referencia_texto=_or_not_found(row["referencia_texto"]),
        url_bulario=row["url_bulario"] or "https://consultas.anvisa.gov.br/#/bulario/q/",
        data_bula=_or_not_found(row["data_bula"]),
        url_fonte=_or_not_found(row["fonte_url"]),
        data_documento=_or_not_found(row["fonte_data_doc"]),
        data_coleta=_or_not_found(row["fonte_data_coleta"]),
        apresentacoes=apresentacoes,
        relacoes=relacoes,
    )
