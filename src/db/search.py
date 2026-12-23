"""Motor de busca SQLite FTS5 com ranking, detecção de ambiguidade e fallback fuzzy leve."""

from __future__ import annotations

import re
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

from src.db.connection import connect
from src.db.fts import ensure_fts_populated
from src.db.migrations import migrate_connection
from src.pipeline.anvisa.normalize import normalize_key

MAX_SEARCH_RESULTS = 50
_FTS_CANDIDATE_POOL = 300
_TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class SearchResultItem:
    """Item agrupado (único por medicamento) retornado pelo motor de busca FTS5."""

    produto_id: int
    nome_comercial: str
    principio_ativo: str
    categoria_regulatoria: str
    fabricante: str
    situacao: str
    numero_registro: str
    fabricantes_count: int = 1


@dataclass(frozen=True)
class SearchResponse:
    """Resposta estruturada do motor de busca FTS5."""

    items: list[SearchResultItem] = field(default_factory=list)
    used_fuzzy: bool = False
    corrected_suggestion: str | None = None
    ambiguous: bool = False
    ambiguity_notice: str | None = None
    elapsed_ms: float = 0.0


def _or_not_found(value: str | None) -> str:
    if value is None:
        return "não encontrado"
    cleaned = str(value).strip()
    return cleaned if cleaned else "não encontrado"


def levenshtein_distance(a: str, b: str, max_dist: int = 2) -> int:
    """Distância de edição (Levenshtein) com corte antecipado por max_dist."""
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if abs(la - lb) > max_dist:
        return max_dist + 1
    if la > lb:
        a, b = b, a
        la, lb = lb, la

    prev = list(range(la + 1))
    for j in range(1, lb + 1):
        curr = [j] + [0] * la
        row_min = j
        bj = b[j - 1]
        for i in range(1, la + 1):
            cost = 0 if a[i - 1] == bj else 1
            val = min(curr[i - 1] + 1, prev[i] + 1, prev[i - 1] + cost)
            curr[i] = val
            if val < row_min:
                row_min = val
        if row_min > max_dist:
            return max_dist + 1
        prev = curr
    return prev[la]


def _build_fts_prefix_query(tokens: list[str]) -> str:
    """Monta consulta FTS5 segura com busca por prefixo em cada token."""
    return " ".join(f'"{tok}"*' for tok in tokens if tok)


def _rows_to_items(rows: list[sqlite3.Row], limit: int = MAX_SEARCH_RESULTS) -> list[SearchResultItem]:
    """Agrupa linhas por (nome, princípio ativo, categoria) eliminando repetições na busca."""
    grouped: dict[tuple[str, str, str], list[sqlite3.Row]] = {}
    order_keys: list[tuple[str, str, str]] = []

    for r in rows:
        nome_key = normalize_key(r["nome_comercial"])
        pa_key = normalize_key(r["principio_ativo_texto"])
        cat_key = normalize_key(r["categoria_regulatoria"])
        gkey = (nome_key, pa_key, cat_key)
        if gkey not in grouped:
            grouped[gkey] = []
            order_keys.append(gkey)
        grouped[gkey].append(r)

    items: list[SearchResultItem] = []
    for gkey in order_keys:
        bucket = grouped[gkey]
        rep = bucket[0]
        distinct_fabs = {
            normalize_key(b["fabricante"])
            for b in bucket
            if b["fabricante"] and str(b["fabricante"]).strip()
        }
        items.append(
            SearchResultItem(
                produto_id=int(rep["produto_id"]),
                nome_comercial=_or_not_found(rep["nome_comercial"]),
                principio_ativo=_or_not_found(rep["principio_ativo_texto"]),
                categoria_regulatoria=_or_not_found(rep["categoria_regulatoria"]),
                fabricante=_or_not_found(rep["fabricante"]),
                situacao=_or_not_found(rep["situacao"]),
                numero_registro=_or_not_found(rep["numero_registro"]),
                fabricantes_count=max(1, len(distinct_fabs)),
            )
        )
        if len(items) >= limit:
            break
    return items


def _run_fts_ranked_query(
    conn: sqlite3.Connection,
    fts_expr: str,
    norm_query: str,
    limit: int,
) -> list[SearchResultItem]:
    """Executa busca FTS5 com pool limitado, filtro de medicamentos reais e agrupamento."""
    prefix_like = f"{norm_query}%"
    rows = conn.execute(
        """
        WITH fts_hits AS (
            SELECT
                produto_id,
                bm25(produto_fts, 10.0, 8.0, 5.0, 2.0, 6.0) AS rank_score
            FROM produto_fts
            WHERE produto_fts MATCH ?
            ORDER BY rank_score
            LIMIT ?
        )
        SELECT
            p.id AS produto_id,
            p.nome_comercial,
            p.principio_ativo_texto,
            p.categoria_regulatoria,
            f.razao_social AS fabricante,
            r.situacao,
            r.numero_registro,
            h.rank_score
        FROM fts_hits h
        JOIN produto p ON p.id = h.produto_id
        LEFT JOIN fabricante f ON f.id = p.fabricante_id
        LEFT JOIN registro r ON r.produto_id = p.id
        WHERE trim(COALESCE(p.principio_ativo_texto, '')) != ''
          AND lower(COALESCE(p.categoria_regulatoria, '')) NOT IN ('baixo risco', 'dinamizado', 'gases medicinais')
        ORDER BY
            CASE
                WHEN p.nome_normalizado = ? THEN 0
                WHEN lower(COALESCE(p.principio_ativo_texto, '')) = ? THEN 1
                WHEN p.nome_normalizado LIKE ? THEN 2
                WHEN lower(COALESCE(p.principio_ativo_texto, '')) LIKE ? THEN 3
                ELSE 4
            END,
            CASE WHEN lower(COALESCE(r.situacao, '')) = 'ativo' THEN 0 ELSE 1 END,
            h.rank_score,
            p.nome_normalizado;
        """,
        (
            fts_expr,
            _FTS_CANDIDATE_POOL,
            norm_query,
            norm_query,
            prefix_like,
            prefix_like,
        ),
    ).fetchall()
    return _rows_to_items(rows, limit=limit)


def _fuzzy_fallback(
    conn: sqlite3.Connection,
    tokens: list[str],
    norm_query: str,
    limit: int,
) -> tuple[list[SearchResultItem], str | None]:
    """Fallback leve para erros de digitação sem carregar o banco inteiro em memória."""
    if not tokens:
        return [], None

    # Estratégia 1: prefixo encurtado direto no índice FTS5 (ex.: 'zolof' -> 'zolo'*)
    longest = max(tokens, key=len)
    if len(longest) >= 4:
        for trim in (1, 2):
            stem = longest[:-trim]
            if len(stem) < 3:
                continue
            alt_tokens = [stem if t == longest else t for t in tokens]
            fts_expr = _build_fts_prefix_query(alt_tokens)
            candidates = _run_fts_ranked_query(conn, fts_expr, norm_query, limit=min(limit, 50))
            if candidates:
                # Filtra/ordena priorizando distância de edição <= 2 no nome ou princípio ativo
                scored: list[tuple[int, SearchResultItem]] = []
                for item in candidates:
                    name_tokens = _TOKEN_RE.findall(normalize_key(item.nome_comercial))
                    pa_tokens = _TOKEN_RE.findall(normalize_key(item.principio_ativo))
                    all_toks = name_tokens + pa_tokens
                    best_d = min(
                        (levenshtein_distance(longest, tok, max_dist=2) for tok in all_toks),
                        default=3,
                    )
                    if best_d <= 2:
                        scored.append((best_d, item))
                if scored:
                    scored.sort(key=lambda pair: pair[0])
                    top_items = [pair[1] for pair in scored[:limit]]
                    suggestion = top_items[0].nome_comercial
                    return top_items, suggestion

    # Estratégia 2: trigramas leves em principio_ativo (~4k linhas) e amostra de produto
    if len(longest) >= 4:
        trigrams = [longest[i : i + 3] for i in range(0, len(longest) - 2)]
        sample_trigrams = trigrams[:3]
        candidate_terms: set[str] = set()
        for tri in sample_trigrams:
            like_tri = f"%{tri}%"
            for row in conn.execute(
                "SELECT nome_normalizado FROM principio_ativo WHERE nome_normalizado LIKE ? LIMIT 100;",
                (like_tri,),
            ):
                candidate_terms.add(row[0])
            for row in conn.execute(
                "SELECT DISTINCT nome_normalizado FROM produto WHERE nome_normalizado LIKE ? LIMIT 100;",
                (like_tri,),
            ):
                candidate_terms.add(row[0])

        best_term: str | None = None
        best_dist = 3
        for term in candidate_terms:
            for tok in _TOKEN_RE.findall(term):
                d = levenshtein_distance(longest, tok, max_dist=2)
                if d < best_dist:
                    best_dist = d
                    best_term = tok
                    if d == 1:
                        break
            if best_dist == 1:
                break

        if best_term is not None:
            alt_tokens = [best_term if t == longest else t for t in tokens]
            fts_expr = _build_fts_prefix_query(alt_tokens)
            items = _run_fts_ranked_query(conn, fts_expr, best_term, limit=limit)
            if items:
                return items, best_term

    return [], None


def _detect_ambiguity(items: list[SearchResultItem], norm_query: str) -> tuple[bool, str | None]:
    """Identifica quando um termo aparece em múltiplos princípios ativos distintos."""
    if len(items) < 2 or not norm_query:
        return False, None

    distinct_pa: list[str] = []
    seen_pa: set[str] = set()
    for item in items[:15]:
        pa_raw = item.principio_ativo
        if not pa_raw or pa_raw == "não encontrado":
            continue
        pa_key = normalize_key(pa_raw)
        if pa_key and pa_key not in seen_pa:
            seen_pa.add(pa_key)
            distinct_pa.append(pa_raw)

    if len(distinct_pa) >= 2:
        # Se o primeiro resultado é um nome comercial exato com princípio ativo único nos matches exatos, não é ambíguo
        exact_pa = {
            normalize_key(i.principio_ativo)
            for i in items
            if normalize_key(i.nome_comercial) == norm_query
            and i.principio_ativo != "não encontrado"
        }
        if len(exact_pa) == 1:
            return False, None

        preview = ", ".join(distinct_pa[:3])
        return True, f"Termo ambíguo: encontrado em múltiplos princípios ativos ({preview}). Refine a busca."

    return False, None


def search_regulatorio_fts(
    db_path: Path,
    query: str,
    limit: int = MAX_SEARCH_RESULTS,
) -> SearchResponse:
    """Executa busca FTS5 em regulatorio.db com ranking, ambiguidade e fallback fuzzy."""
    t0 = time.perf_counter()
    if not db_path.exists():
        return SearchResponse(elapsed_ms=0.0)

    effective_limit = max(1, min(int(limit), MAX_SEARCH_RESULTS))
    raw_query = (query or "").strip()
    norm_query = normalize_key(raw_query)

    conn = connect(db_path)
    try:
        migrate_connection(conn, "regulatorio")
        ensure_fts_populated(conn)

        if not norm_query:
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
            elapsed = (time.perf_counter() - t0) * 1000.0
            return SearchResponse(items=_rows_to_items(rows), elapsed_ms=elapsed)

        tokens = _TOKEN_RE.findall(norm_query)
        if not tokens:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return SearchResponse(elapsed_ms=elapsed)

        fts_expr = _build_fts_prefix_query(tokens)
        items = _run_fts_ranked_query(conn, fts_expr, norm_query, limit=effective_limit)
        used_fuzzy = False
        suggestion: str | None = None

        if not items:
            items, suggestion = _fuzzy_fallback(conn, tokens, norm_query, limit=effective_limit)
            used_fuzzy = bool(items)

        ambiguous, ambiguity_notice = _detect_ambiguity(items, norm_query)
        elapsed = (time.perf_counter() - t0) * 1000.0
        return SearchResponse(
            items=items,
            used_fuzzy=used_fuzzy,
            corrected_suggestion=suggestion,
            ambiguous=ambiguous,
            ambiguity_notice=ambiguity_notice,
            elapsed_ms=elapsed,
        )
    except sqlite3.Error:
        elapsed = (time.perf_counter() - t0) * 1000.0
        return SearchResponse(elapsed_ms=elapsed)
    finally:
        conn.close()
