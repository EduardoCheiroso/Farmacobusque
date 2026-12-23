"""Leitura somente-leitura de seções de bula em conteudo.db para a interface (Etapa 8)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from src.db.connection import connect
from src.pipeline.anvisa.normalize import normalize_key

BULA_SECTION_ORDER: tuple[str, ...] = (
    "indicacoes",
    "caracteristicas_farmacologicas",
    "contraindicacoes",
    "advertencias_precaucoes",
    "interacoes_medicamentosas",
    "reacoes_adversas",
)

BULA_SECTION_TITLES: dict[str, str] = {
    "indicacoes": "Indicações",
    "caracteristicas_farmacologicas": "Características farmacológicas (mecanismo de ação)",
    "contraindicacoes": "Contraindicações",
    "advertencias_precaucoes": "Advertências e precauções",
    "interacoes_medicamentosas": "Interações medicamentosas",
    "reacoes_adversas": "Reações adversas",
}


@dataclass(frozen=True)
class BulaSectionView:
    """Seção de bula pronta para exibição na ficha do medicamento."""

    secao: str
    titulo: str
    conteudo: str
    data_bula: str
    rotulo_origem: str
    url_fonte: str
    data_coleta: str


@dataclass(frozen=True)
class ArticleView:
    """Metadados de artigo científico prontos para exibição na ficha."""

    base_origem: str
    identificador_externo: str
    doi: str
    titulo: str
    autores: str
    periodico: str
    ano_publicacao: str
    url_artigo: str
    rotulo_origem: str
    data_coleta: str


@dataclass(frozen=True)
class ConditionSearchItem:
    """Condição clínica encontrada na barra de busca única."""

    condicao_id: int
    nome: str
    descricao: str


@dataclass(frozen=True)
class ConditionAssociationView:
    """Associação individual condição -> princípio ativo/produto com rótulo e fonte."""

    nome_principio_ou_produto: str
    tipo_evidencia: str
    rotulo_exibicao: str
    trecho_referencia: str
    url_fonte: str
    data_fonte: str


@dataclass(frozen=True)
class ConditionDetailView:
    """Detalhes de uma condição com os dois blocos estritamente separados."""

    condicao_id: int
    nome: str
    descricao: str
    indicacoes_bula: list[ConditionAssociationView] = field(default_factory=list)
    estudados_literatura: list[ConditionAssociationView] = field(default_factory=list)


def get_bula_sections(
    conteudo_db_path: Path | None,
    produto_id: int,
    numero_registro: str | None = None,
) -> list[BulaSectionView]:
    """Lê seções extraídas de conteudo.db sem erro se o arquivo ou produto não existir."""
    if conteudo_db_path is None:
        return []
    db_path = Path(conteudo_db_path)
    if not db_path.exists():
        return []

    conn = connect(db_path)
    try:
        rows = conn.execute(
            """
            SELECT
                sb.secao,
                sb.conteudo,
                sb.data_bula,
                sb.rotulo_origem,
                f.url AS url_fonte,
                f.data_coleta
            FROM secao_bula sb
            JOIN fonte f ON f.id = sb.fonte_id
            WHERE sb.produto_id = ?
            ORDER BY sb.id;
            """,
            (produto_id,),
        ).fetchall()

        if not rows and numero_registro and numero_registro != "não encontrado":
            rows = conn.execute(
                """
                SELECT
                    sb.secao,
                    sb.conteudo,
                    sb.data_bula,
                    sb.rotulo_origem,
                    f.url AS url_fonte,
                    f.data_coleta
                FROM secao_bula sb
                JOIN fonte f ON f.id = sb.fonte_id
                WHERE sb.numero_registro = ?
                ORDER BY sb.id;
                """,
                (numero_registro,),
            ).fetchall()
    except sqlite3.Error:
        return []
    finally:
        conn.close()

    views: list[BulaSectionView] = []
    for r in rows:
        sec_key = str(r["secao"] or "")
        if "posologia" in sec_key.lower():
            continue
        views.append(
            BulaSectionView(
                secao=sec_key,
                titulo=BULA_SECTION_TITLES.get(sec_key, sec_key),
                conteudo=str(r["conteudo"] or "não extraído"),
                data_bula=str(r["data_bula"] or r["data_coleta"] or "não encontrado"),
                rotulo_origem=str(r["rotulo_origem"] or "Extraído automaticamente da bula"),
                url_fonte=str(r["url_fonte"] or "https://consultas.anvisa.gov.br/#/bulario/q/"),
                data_coleta=str(r["data_coleta"] or "não encontrado"),
            )
        )

    order_map = {k: i for i, k in enumerate(BULA_SECTION_ORDER)}
    views.sort(key=lambda v: order_map.get(v.secao, 99))
    return views


def get_articles_for_product(
    conteudo_db_path: Path | None,
    principio_ativo_id: int | None,
    produto_id: int | None = None,
    limit: int = 20,
) -> list[ArticleView]:
    """Lê metadados de artigos científicos de conteudo.db sem erro se ausente."""
    if conteudo_db_path is None:
        return []
    db_path = Path(conteudo_db_path)
    if not db_path.exists():
        return []
    if principio_ativo_id is None and produto_id is None:
        return []

    effective_limit = max(1, min(int(limit), 50))
    conn = connect(db_path)
    try:
        rows = conn.execute(
            """
            SELECT
                a.base_origem,
                a.identificador_externo,
                a.doi,
                a.titulo,
                a.autores,
                a.periodico,
                a.ano_publicacao,
                a.url_artigo,
                a.rotulo_origem,
                f.data_coleta
            FROM artigo a
            JOIN fonte f ON f.id = a.fonte_id
            WHERE (a.principio_ativo_id = ? AND ? IS NOT NULL)
               OR (a.produto_id = ? AND ? IS NOT NULL)
            ORDER BY COALESCE(a.ano_publicacao, 0) DESC, a.id ASC
            LIMIT ?;
            """,
            (principio_ativo_id, principio_ativo_id, produto_id, produto_id, effective_limit),
        ).fetchall()
    except sqlite3.Error:
        return []
    finally:
        conn.close()

    return [
        ArticleView(
            base_origem=str(r["base_origem"] or "").upper(),
            identificador_externo=str(r["identificador_externo"] or "não encontrado"),
            doi=str(r["doi"] or "não encontrado"),
            titulo=str(r["titulo"] or "não encontrado"),
            autores=str(r["autores"] or "não encontrado"),
            periodico=str(r["periodico"] or "não encontrado"),
            ano_publicacao=str(r["ano_publicacao"]) if r["ano_publicacao"] is not None else "não encontrado",
            url_artigo=str(r["url_artigo"] or ""),
            rotulo_origem=str(r["rotulo_origem"] or "Estudado na literatura"),
            data_coleta=str(r["data_coleta"] or "não encontrado"),
        )
        for r in rows
    ]


def search_conditions(
    conteudo_db_path: Path | None,
    query: str,
    limit: int = 10,
) -> list[ConditionSearchItem]:
    """Busca condições clínicas por nome, sinônimo ou sigla (sem acento/caixa)."""
    if conteudo_db_path is None:
        return []
    db_path = Path(conteudo_db_path)
    if not db_path.exists():
        return []
    norm_q = normalize_key(query)
    if not norm_q:
        return []

    conn = connect(db_path)
    try:
        rows = conn.execute(
            "SELECT id, nome, nome_normalizado, COALESCE(descricao, '') AS descricao FROM condicao ORDER BY nome;"
        ).fetchall()
    except sqlite3.Error:
        return []
    finally:
        conn.close()

    scored: list[tuple[int, ConditionSearchItem]] = []
    for r in rows:
        nome_norm = str(r["nome_normalizado"] or "")
        desc_norm = normalize_key(str(r["descricao"] or ""))
        if norm_q == nome_norm:
            score = 0
        elif norm_q in [normalize_key(tok) for tok in str(r["descricao"] or "").replace("|", ",").split(",")]:
            score = 1
        elif nome_norm.startswith(norm_q):
            score = 2
        elif norm_q in nome_norm or norm_q in desc_norm:
            score = 3
        else:
            continue
        scored.append(
            (
                score,
                ConditionSearchItem(
                    condicao_id=int(r["id"]),
                    nome=str(r["nome"]),
                    descricao=str(r["descricao"] or ""),
                ),
            )
        )

    scored.sort(key=lambda pair: (pair[0], pair[1].nome))
    return [pair[1] for pair in scored[: max(1, int(limit))]]


def _resolve_names_from_regulatorio(
    regulatorio_db_path: Path | None,
    pa_ids: set[int],
    prod_ids: set[int],
) -> tuple[dict[int, str], dict[int, str]]:
    pa_names: dict[int, str] = {}
    prod_names: dict[int, str] = {}
    if regulatorio_db_path is None or not Path(regulatorio_db_path).exists():
        return pa_names, prod_names
    if not pa_ids and not prod_ids:
        return pa_names, prod_names

    conn = connect(Path(regulatorio_db_path))
    try:
        if pa_ids:
            placeholders = ",".join("?" for _ in pa_ids)
            for r in conn.execute(
                f"SELECT id, nome FROM principio_ativo WHERE id IN ({placeholders});",
                tuple(pa_ids),
            ):
                pa_names[int(r["id"])] = str(r["nome"])
        if prod_ids:
            placeholders = ",".join("?" for _ in prod_ids)
            for r in conn.execute(
                f"SELECT id, nome_comercial, principio_ativo_texto FROM produto WHERE id IN ({placeholders});",
                tuple(prod_ids),
            ):
                pa_txt = str(r["principio_ativo_texto"] or "").strip()
                nome_com = str(r["nome_comercial"] or "").strip()
                prod_names[int(r["id"])] = f"{pa_txt} ({nome_com})" if pa_txt else nome_com
    except sqlite3.Error:
        pass
    finally:
        conn.close()
    return pa_names, prod_names


def get_condition_detail(
    conteudo_db_path: Path | None,
    regulatorio_db_path: Path | None,
    condicao_id: int,
) -> ConditionDetailView | None:
    """Retorna os princípios ativos associados à condição, separados em bula vs. literatura."""
    if conteudo_db_path is None:
        return None
    db_path = Path(conteudo_db_path)
    if not db_path.exists():
        return None

    conn = connect(db_path)
    try:
        crow = conn.execute(
            "SELECT id, nome, COALESCE(descricao, '') AS descricao FROM condicao WHERE id = ? LIMIT 1;",
            (condicao_id,),
        ).fetchone()
        if crow is None:
            return None

        arows = conn.execute(
            """
            SELECT
                ac.principio_ativo_id,
                ac.produto_id,
                ac.tipo_evidencia,
                ac.rotulo_exibicao,
                ac.trecho_referencia,
                COALESCE(art.url_artigo, f.url) AS url_fonte,
                COALESCE(sb.data_bula, art.data_publicacao, f.data_documento, f.data_coleta) AS data_fonte
            FROM associacao_condicao ac
            JOIN fonte f ON f.id = ac.fonte_id
            LEFT JOIN artigo art ON art.id = ac.artigo_id
            LEFT JOIN secao_bula sb ON sb.id = ac.secao_bula_id
            WHERE ac.condicao_id = ?
            ORDER BY ac.tipo_evidencia, ac.id;
            """,
            (condicao_id,),
        ).fetchall()
    except sqlite3.Error:
        return None
    finally:
        conn.close()

    pa_ids = {int(r["principio_ativo_id"]) for r in arows if r["principio_ativo_id"] is not None}
    prod_ids = {int(r["produto_id"]) for r in arows if r["produto_id"] is not None}
    pa_names, prod_names = _resolve_names_from_regulatorio(regulatorio_db_path, pa_ids, prod_ids)

    bula_list: list[ConditionAssociationView] = []
    lit_list: list[ConditionAssociationView] = []

    for r in arows:
        pa_id = int(r["principio_ativo_id"]) if r["principio_ativo_id"] is not None else None
        prod_id = int(r["produto_id"]) if r["produto_id"] is not None else None
        nome_assoc = (
            pa_names.get(pa_id)
            or prod_names.get(prod_id)
            or (f"Princípio ativo #{pa_id}" if pa_id is not None else f"Produto #{prod_id}")
        )
        view = ConditionAssociationView(
            nome_principio_ou_produto=nome_assoc,
            tipo_evidencia=str(r["tipo_evidencia"]),
            rotulo_exibicao=str(r["rotulo_exibicao"]),
            trecho_referencia=str(r["trecho_referencia"] or "não encontrado"),
            url_fonte=str(r["url_fonte"] or "não encontrado"),
            data_fonte=str(r["data_fonte"] or "não encontrado"),
        )
        if view.tipo_evidencia == "indicacao_bula":
            bula_list.append(view)
        elif view.tipo_evidencia == "estudado_literatura":
            lit_list.append(view)

    return ConditionDetailView(
        condicao_id=int(crow["id"]),
        nome=str(crow["nome"]),
        descricao=str(crow["descricao"] or ""),
        indicacoes_bula=bula_list,
        estudados_literatura=lit_list,
    )


def get_conditions_for_product(
    conteudo_db_path: Path | None,
    principio_ativo_id: int | None,
    produto_id: int | None = None,
) -> list[tuple[str, str]]:
    """Retorna lista de (condicao_nome, rotulo_exibicao) para exibir como chips na ficha."""
    if conteudo_db_path is None:
        return []
    db_path = Path(conteudo_db_path)
    if not db_path.exists():
        return []
    if principio_ativo_id is None and produto_id is None:
        return []

    conn = connect(db_path)
    try:
        rows = conn.execute(
            """
            SELECT DISTINCT c.nome, ac.rotulo_exibicao
            FROM associacao_condicao ac
            JOIN condicao c ON c.id = ac.condicao_id
            WHERE (ac.principio_ativo_id = ? AND ? IS NOT NULL)
               OR (ac.produto_id = ? AND ? IS NOT NULL)
            ORDER BY ac.tipo_evidencia, c.nome
            LIMIT 20;
            """,
            (principio_ativo_id, principio_ativo_id, produto_id, produto_id),
        ).fetchall()
        return [(str(r["nome"]), str(r["rotulo_exibicao"])) for r in rows]
    except sqlite3.Error:
        return []
    finally:
        conn.close()
