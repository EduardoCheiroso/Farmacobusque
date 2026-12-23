"""Pipeline de associação determinística condição -> princípio ativo em conteudo.db (Etapa 10).

- 'Indicação em bula': exclusivamente a partir de secao_bula (secao = 'indicacoes').
- 'Estudado na literatura': exclusivamente a partir de artigo (título/metadados).
- Nunca classifica uso off-label automaticamente e nunca mistura os dois rótulos.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from src.db.connection import connect
from src.db.migrations import init_database
from src.pipeline.anvisa.normalize import normalize_key

DEFAULT_CONDICOES_PATH = Path(__file__).resolve().parent / "lista_condicoes.json"
CONTROLLED_LIST_URL = "local://lista_condicoes.json"


@dataclass(frozen=True)
class ConditionSpec:
    """Especificação controlada de uma condição clínica."""

    nome: str
    grupo: str
    sinonimos_pt: tuple[str, ...]
    termos_en: tuple[str, ...]


@dataclass
class CondicoesImportReport:
    """Relatório simples de associações encontradas para conferência manual."""

    total_condicoes: int = 0
    condicoes_com_associacao: int = 0
    associacoes_bula: int = 0
    associacoes_literatura: int = 0
    resumo_por_condicao: dict[str, dict[str, int]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def format_summary(self) -> str:
        lines = [
            f"Condições carregadas: {self.total_condicoes} | Com associação: {self.condicoes_com_associacao}",
            f"Associações 'Indicação em bula': {self.associacoes_bula}",
            f"Associações 'Estudado na literatura': {self.associacoes_literatura}",
        ]
        for cond, stats in sorted(self.resumo_por_condicao.items()):
            lines.append(
                f"  - {cond}: bula={stats['indicacao_bula']}, literatura={stats['estudado_literatura']}"
            )
        return "\n".join(lines)


def load_controlled_conditions(lista_path: Path | None = None) -> list[ConditionSpec]:
    """Carrega a lista controlada de 60 condições clínicas."""
    path = Path(lista_path) if lista_path is not None else DEFAULT_CONDICOES_PATH
    raw = json.loads(path.read_text(encoding="utf-8"))
    specs: list[ConditionSpec] = []
    for item in raw:
        specs.append(
            ConditionSpec(
                nome=str(item["nome"]).strip(),
                grupo=str(item.get("grupo") or "").strip(),
                sinonimos_pt=tuple(str(s).strip() for s in item.get("sinonimos_pt", []) if str(s).strip()),
                termos_en=tuple(str(t).strip() for t in item.get("termos_en", []) if str(t).strip()),
            )
        )
    return specs


def _compile_term_patterns(terms: tuple[str, ...]) -> list[re.Pattern[str]]:
    patterns: list[re.Pattern[str]] = []
    seen: set[str] = set()
    for term in terms:
        norm = normalize_key(term)
        if not norm or norm in seen:
            continue
        seen.add(norm)
        # Fronteira de palavra para evitar falsos positivos com siglas curtas (ex.: TOC, HAS, ITU)
        patterns.append(re.compile(rf"(?<![a-z0-9]){re.escape(norm)}(?![a-z0-9])"))
    return patterns


def _find_first_match(norm_text: str, patterns: list[re.Pattern[str]]) -> re.Match[str] | None:
    for pat in patterns:
        match = pat.search(norm_text)
        if match is not None:
            return match
    return None


def _extract_snippet(original_text: str, max_len: int = 220) -> str:
    cleaned = re.sub(r"\s+", " ", original_text).strip()
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 1].rstrip() + "…"


def _load_produto_pa_map(regulatorio_db_path: Path | None) -> dict[int, int]:
    """Mapeia produto_id -> principio_ativo_id a partir de regulatorio.db (quando disponível)."""
    if regulatorio_db_path is None or not Path(regulatorio_db_path).exists():
        return {}
    conn = connect(Path(regulatorio_db_path))
    try:
        return {
            int(r["id"]): int(r["principio_ativo_id"])
            for r in conn.execute(
                "SELECT id, principio_ativo_id FROM produto WHERE principio_ativo_id IS NOT NULL;"
            )
        }
    except sqlite3.Error:
        return {}
    finally:
        conn.close()


def build_condicoes_in_conteudo_db(
    conteudo_db_path: Path,
    regulatorio_db_path: Path | None = None,
    lista_path: Path | None = None,
) -> CondicoesImportReport:
    """Grava as 60 condições controladas e associações separadas em conteudo.db."""
    conteudo_db_path = Path(conteudo_db_path)
    init_database(conteudo_db_path, "conteudo")

    specs = load_controlled_conditions(lista_path)
    prod_to_pa = _load_produto_pa_map(regulatorio_db_path)
    now_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    report = CondicoesImportReport(total_condicoes=len(specs))

    conn = connect(conteudo_db_path)
    try:
        with conn:
            fonte_lista_id = conn.execute(
                """
                INSERT INTO fonte (nome, url, data_documento, data_coleta, licenca, observacoes)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    "Lista controlada de 60 condições clínicas (Farmacobusque)",
                    CONTROLLED_LIST_URL,
                    now_date,
                    now_date,
                    "Lista controlada interna do pipeline",
                    "Associação determinística sem classificação off-label",
                ),
            ).lastrowid

            # Reconstrói condições e associações de forma idempotente
            conn.execute("DELETE FROM associacao_condicao;")
            conn.execute("DELETE FROM condicao;")

            cond_ids: list[tuple[int, ConditionSpec, list[re.Pattern[str]], list[re.Pattern[str]]]] = []
            for spec in specs:
                norm_nome = normalize_key(spec.nome)
                # Guarda sinônimos/siglas controlados em descricao para busca offline na UI
                sinonimos_meta = f"{spec.grupo} | " + ", ".join(spec.sinonimos_pt)
                cid = conn.execute(
                    """
                    INSERT INTO condicao (nome, nome_normalizado, codigo_cid, descricao, fonte_id)
                    VALUES (?, ?, NULL, ?, ?)
                    """,
                    (spec.nome, norm_nome, sinonimos_meta, fonte_lista_id),
                ).lastrowid
                pt_pats = _compile_term_patterns((spec.nome,) + spec.sinonimos_pt)
                lit_pats = _compile_term_patterns((spec.nome,) + spec.sinonimos_pt + spec.termos_en)
                cond_ids.append((cid, spec, pt_pats, lit_pats))

            # Carrega seções 'indicacoes' de secao_bula
            bula_rows = conn.execute(
                """
                SELECT id, produto_id, conteudo, fonte_id
                FROM secao_bula
                WHERE lower(secao) = 'indicacoes'
                  AND trim(COALESCE(conteudo, '')) != ''
                  AND lower(trim(conteudo)) != 'não extraído';
                """
            ).fetchall()

            # Carrega artigos já coletados
            art_rows = conn.execute(
                """
                SELECT id, principio_ativo_id, produto_id, titulo, resumo, fonte_id
                FROM artigo;
                """
            ).fetchall()

            for cid, spec, pt_pats, lit_pats in cond_ids:
                bula_count = 0
                lit_count = 0
                seen_bula: set[tuple[int | None, int | None]] = set()
                seen_lit: set[tuple[int | None, int | None, int]] = set()

                # 1. Rótulo "Indicação em bula" — EXCLUSIVAMENTE a partir de secao_bula ('indicacoes')
                for brow in bula_rows:
                    norm_content = normalize_key(brow["conteudo"])
                    if _find_first_match(norm_content, pt_pats) is None:
                        continue
                    prod_id = int(brow["produto_id"])
                    pa_id = prod_to_pa.get(prod_id)
                    dedup_key = (pa_id, prod_id)
                    if dedup_key in seen_bula:
                        continue
                    seen_bula.add(dedup_key)

                    conn.execute(
                        """
                        INSERT INTO associacao_condicao (
                            condicao_id, principio_ativo_id, produto_id, artigo_id, secao_bula_id,
                            tipo_evidencia, rotulo_exibicao, trecho_referencia, fonte_id
                        ) VALUES (?, ?, ?, NULL, ?, 'indicacao_bula', 'Indicação em bula', ?, ?)
                        """,
                        (
                            cid,
                            pa_id,
                            prod_id,
                            int(brow["id"]),
                            _extract_snippet(str(brow["conteudo"])),
                            int(brow["fonte_id"]),
                        ),
                    )
                    bula_count += 1
                    report.associacoes_bula += 1

                # 2. Rótulo "Estudado na literatura" — EXCLUSIVAMENTE a partir de artigo
                for arow in art_rows:
                    text_to_check = f"{arow['titulo'] or ''} {arow['resumo'] or ''}"
                    norm_art = normalize_key(text_to_check)
                    if _find_first_match(norm_art, lit_pats) is None:
                        continue
                    pa_id = int(arow["principio_ativo_id"]) if arow["principio_ativo_id"] is not None else None
                    prod_id = int(arow["produto_id"]) if arow["produto_id"] is not None else None
                    art_id = int(arow["id"])
                    dedup_key = (pa_id, prod_id, art_id)
                    if dedup_key in seen_lit:
                        continue
                    seen_lit.add(dedup_key)

                    conn.execute(
                        """
                        INSERT INTO associacao_condicao (
                            condicao_id, principio_ativo_id, produto_id, artigo_id, secao_bula_id,
                            tipo_evidencia, rotulo_exibicao, trecho_referencia, fonte_id
                        ) VALUES (?, ?, ?, ?, NULL, 'estudado_literatura', 'Estudado na literatura', ?, ?)
                        """,
                        (
                            cid,
                            pa_id,
                            prod_id,
                            art_id,
                            _extract_snippet(str(arow["titulo"] or "")),
                            int(arow["fonte_id"]),
                        ),
                    )
                    lit_count += 1
                    report.associacoes_literatura += 1

                if bula_count > 0 or lit_count > 0:
                    report.condicoes_com_associacao += 1
                    report.resumo_por_condicao[spec.nome] = {
                        "indicacao_bula": bula_count,
                        "estudado_literatura": lit_count,
                    }
    finally:
        conn.close()

    return report
