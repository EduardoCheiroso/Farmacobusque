"""Consultas leves sob demanda em regulatorio.db para a interface (Etapa 6)."""

from __future__ import annotations

import html
import re
import sqlite3
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path

from src.db.connection import connect
from src.db.search import (
    MAX_SEARCH_RESULTS,
    SearchResponse,
    SearchResultItem as SearchItem,
    search_regulatorio_fts,
)
from src.pipeline.anvisa.download import BULARIO_BASE_URL
from src.pipeline.anvisa.normalize import normalize_key

_ONLY_CODES_RE = re.compile(r"^[\d\s,;.\-]+$")
_CONC_WITH_UNIT_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:mg/ml|mcg/ml|ui/ml|mg/g|mcg/g|g/ml|mg/dose|mcg/dose|mg|mcg|ug|g|ui|%)\b",
    re.IGNORECASE,
)

ROUTE_UNINFORMED_TEXT = "Não informada na base — conferir na bula"


def derive_administration_routes(formas: list[str]) -> list[str]:
    """Deriva vias de administração de forma determinística apenas quando inequívocas."""
    routes: list[str] = []
    seen: set[str] = set()

    def _add(route: str) -> None:
        if route not in seen:
            seen.add(route)
            routes.append(route)

    for raw in formas:
        norm = normalize_key(raw)
        if not norm:
            continue
        if any(k in norm for k in ("vaginal", "ovulo")):
            _add("Vaginal")
        elif any(k in norm for k in ("supositorio", "enema", "retal")):
            _add("Retal")
        elif any(k in norm for k in ("colirio", "oftalmic")):
            _add("Oftálmica")
        elif any(k in norm for k in ("otologic",)):
            _add("Otológica")
        elif any(k in norm for k in ("nasal",)):
            _add("Nasal")
        elif any(k in norm for k in ("aerossol", "inalat", "inalacao")):
            _add("Inalatória")
        elif any(k in norm for k in ("injetavel", "po liofilizado", "infusao")):
            _add("Injetável")
        elif any(
            k in norm
            for k in (
                "creme",
                "pomada",
                "gel",
                "locao",
                "dermatologic",
                "topica",
                "topico",
                "shampoo",
                "xampu",
                "esmalte",
            )
        ):
            _add("Tópica / Dermatológica")
        elif any(
            k in norm
            for k in (
                "comprimido",
                "capsula",
                "dragea",
                "pastilha",
                "suspensao oral",
                "solucao oral",
                "xarope",
                "elixir",
                "granulado",
                "po oral",
                "emulsao oral",
                "oral",
            )
        ):
            _add("Oral")

    return routes


@dataclass(frozen=True)
class ManufacturerEntry:
    """Fabricante/detentor vinculado ao medicamento agrupado."""

    razao_social: str
    cnpj: str
    numero_registro: str
    situacao: str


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
    principio_ativo_id: int | None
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
    fabricantes: list[ManufacturerEntry] = field(default_factory=list)
    formas_farmaceuticas: list[str] = field(default_factory=list)
    vias_administracao: list[str] = field(default_factory=list)
    concentracoes: list[str] = field(default_factory=list)
    classe_terapeutica: str = "não encontrado"
    publico_uso: str = "não encontrado"


def _or_not_found(value: str | None) -> str:
    if value is None:
        return "não encontrado"
    cleaned = html.unescape(str(value)).strip()
    return cleaned if cleaned else "não encontrado"


def _is_human_readable_label(value: str | None) -> bool:
    if not value:
        return False
    cleaned = html.unescape(value).strip()
    if not cleaned or _ONLY_CODES_RE.match(cleaned):
        return False
    return True


def search_products(db_path: Path, query: str, limit: int = MAX_SEARCH_RESULTS) -> list[SearchItem]:
    """Busca em regulatorio.db via motor FTS5, sempre limitada a no máximo 50 itens."""
    return search_regulatorio_fts(db_path=db_path, query=query, limit=limit).items


def search_products_response(
    db_path: Path, query: str, limit: int = MAX_SEARCH_RESULTS
) -> SearchResponse:
    """Executa busca FTS5 retornando itens, aviso de ambiguidade e metadados fuzzy."""
    return search_regulatorio_fts(db_path=db_path, query=query, limit=limit)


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

        # Busca todos os registros irmãos do mesmo medicamento agrupado (para Fabricantes, Vias e Concentrações)
        sibling_rows = conn.execute(
            """
            SELECT
                p.id AS pid,
                p.forma_fisica,
                fab.razao_social AS fab_razao,
                fab.cnpj AS fab_cnpj,
                reg.numero_registro,
                reg.situacao AS reg_situacao
            FROM produto p
            LEFT JOIN fabricante fab ON fab.id = p.fabricante_id
            LEFT JOIN registro reg ON reg.produto_id = p.id
            WHERE p.nome_normalizado = ?
              AND lower(COALESCE(p.principio_ativo_texto, '')) = lower(COALESCE(?, ''))
              AND lower(COALESCE(p.categoria_regulatoria, '')) = lower(COALESCE(?, ''))
            ORDER BY CASE WHEN lower(COALESCE(reg.situacao, '')) = 'ativo' THEN 0 ELSE 1 END, fab.razao_social
            LIMIT 100;
            """,
            (row["nome_normalizado"], row["principio_ativo_texto"], row["categoria_regulatoria"]),
        ).fetchall()

        sibling_ids = [int(s["pid"]) for s in sibling_rows] or [produto_id]
        placeholders = ",".join("?" for _ in sibling_ids)

        ap_rows = conn.execute(
            f"SELECT descricao, concentracao, forma_fisica FROM apresentacao WHERE produto_id IN ({placeholders}) LIMIT 40;",
            tuple(sibling_ids),
        ).fetchall()

        apresentacoes_seen: set[str] = set()
        apresentacoes: list[str] = []
        concentracoes_seen: set[str] = set()
        concentracoes: list[str] = []
        formas_seen: set[str] = set()
        formas_farmaceuticas: list[str] = []

        for s in sibling_rows:
            if _is_human_readable_label(s["forma_fisica"]):
                for part in str(s["forma_fisica"]).split(","):
                    p_clean = html.unescape(part).strip()
                    if p_clean and p_clean.lower() not in formas_seen:
                        formas_seen.add(p_clean.lower())
                        formas_farmaceuticas.append(p_clean)

        for r in ap_rows:
            desc = html.unescape(str(r["descricao"] or "")).strip()
            if desc and desc.lower() not in apresentacoes_seen and len(apresentacoes) < 12:
                apresentacoes_seen.add(desc.lower())
                apresentacoes.append(desc)
            conc_raw = str(r["concentracao"] or "").strip()
            if conc_raw:
                for cpart in conc_raw.split(","):
                    c_clean = cpart.strip()
                    if (
                        c_clean
                        and _CONC_WITH_UNIT_RE.search(c_clean)
                        and c_clean.lower() not in concentracoes_seen
                        and len(concentracoes) < 16
                    ):
                        concentracoes_seen.add(c_clean.lower())
                        concentracoes.append(c_clean)
            if _is_human_readable_label(r["forma_fisica"]):
                for part in str(r["forma_fisica"]).split(","):
                    p_clean = html.unescape(part).strip()
                    if p_clean and p_clean.lower() not in formas_seen:
                        formas_seen.add(p_clean.lower())
                        formas_farmaceuticas.append(p_clean)

        fabricantes: list[ManufacturerEntry] = []
        fab_seen: set[tuple[str, str]] = set()
        for s in sibling_rows:
            razao = _or_not_found(s["fab_razao"])
            cnpj = _or_not_found(s["fab_cnpj"])
            reg_n = _or_not_found(s["numero_registro"])
            sit = _or_not_found(s["reg_situacao"])
            fkey = (razao.lower(), reg_n)
            if fkey not in fab_seen and razao != "não encontrado":
                fab_seen.add(fkey)
                fabricantes.append(
                    ManufacturerEntry(
                        razao_social=razao, cnpj=cnpj, numero_registro=reg_n, situacao=sit
                    )
                )

        # Relações saindo deste produto (deduplicadas)
        rel_out = conn.execute(
            """
            SELECT DISTINCT
                rp.tipo,
                rp.intercambialidade,
                COALESCE(pref.nome_comercial, rp.referencia_nome_origem) AS nome_alvo
            FROM relacao_produto rp
            LEFT JOIN produto pref ON pref.id = rp.produto_referencia_id
            WHERE rp.produto_id = ?
            LIMIT 30;
            """,
            (produto_id,),
        ).fetchall()

        # Relações chegando neste produto (deduplicadas por nome)
        rel_in = conn.execute(
            """
            SELECT DISTINCT
                rp.tipo,
                rp.intercambialidade,
                pchild.nome_comercial AS nome_filho
            FROM relacao_produto rp
            JOIN produto pchild ON pchild.id = rp.produto_id
            WHERE rp.produto_referencia_id = ? AND rp.produto_id != ?
            ORDER BY rp.tipo, pchild.nome_normalizado
            LIMIT 30;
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

    nome_com = _or_not_found(row["nome_comercial"])
    bulario_url = f"{BULARIO_BASE_URL}?nomeProduto={urllib.parse.quote(nome_com)}"
    vias = derive_administration_routes(formas_farmaceuticas)
    raw_restr = row["restricao_uso"]
    publico_uso = _or_not_found(raw_restr) if _is_human_readable_label(raw_restr) else "não encontrado"
    classe_terap = _or_not_found(row["classe_terapeutica"])

    return ProductDetail(
        produto_id=int(row["id"]),
        principio_ativo_id=int(row["principio_ativo_id"]) if row["principio_ativo_id"] is not None else None,
        nome_comercial=nome_com,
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
        restricao_uso=_or_not_found(raw_restr),
        forma_fisica=", ".join(formas_farmaceuticas) if formas_farmaceuticas else _or_not_found(row["forma_fisica"]),
        referencia_texto=_or_not_found(row["referencia_texto"]),
        url_bulario=bulario_url,
        data_bula=_or_not_found(row["data_bula"]),
        url_fonte=_or_not_found(row["fonte_url"]),
        data_documento=_or_not_found(row["fonte_data_doc"]),
        data_coleta=_or_not_found(row["fonte_data_coleta"]),
        apresentacoes=apresentacoes,
        relacoes=relacoes,
        fabricantes=fabricantes,
        formas_farmaceuticas=formas_farmaceuticas,
        vias_administracao=vias,
        concentracoes=concentracoes,
        classe_terapeutica=classe_terap,
        publico_uso=publico_uso,
    )
