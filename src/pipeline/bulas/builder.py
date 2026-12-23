"""Construtor da camada de bulas em conteudo.db e relatório de cobertura (Etapa 8)."""

from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from src.db.connection import connect
from src.db.migrations import init_database
from src.pipeline.anvisa.normalize import normalize_key
from src.pipeline.bulas.collector import BulaManifestEntry, load_manifest
from src.pipeline.bulas.extractor import (
    NOT_EXTRACTED,
    TARGET_SECTIONS,
    extract_rdc47_sections,
    extract_text_from_pdf,
)


@dataclass
class BulasImportReport:
    """Relatório de extração de bulas e cobertura por seção/princípio ativo."""

    total_bulas: int = 0
    bulas_processadas: int = 0
    bulas_com_erro: int = 0
    secoes_gravadas: int = 0
    cobertura_por_secao: dict[str, float] = field(default_factory=dict)
    cobertura_por_principio_ativo: dict[str, dict[str, bool]] = field(default_factory=dict)
    erros: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def format_summary(self) -> str:
        lines = [
            f"Bulas no manifesto: {self.total_bulas} | Processadas: {self.bulas_processadas} | Erros: {self.bulas_com_erro}",
            f"Seções gravadas em conteudo.db: {self.secoes_gravadas}",
            "Cobertura por seção (% encontrada):",
        ]
        for sec, pct in self.cobertura_por_secao.items():
            lines.append(f"  - {sec}: {pct:.1f}%")
        if self.erros:
            lines.append("Erros:")
            for err in self.erros:
                lines.append(f"  - {err}")
        return "\n".join(lines)


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _resolve_produto_id(
    entry: BulaManifestEntry,
    reg_conn: sqlite3.Connection | None,
) -> int | None:
    if entry.produto_id is not None:
        return int(entry.produto_id)
    if reg_conn is None:
        return None
    if entry.numero_registro:
        row = reg_conn.execute(
            "SELECT produto_id FROM registro WHERE numero_registro = ? LIMIT 1;",
            (entry.numero_registro,),
        ).fetchone()
        if row is not None:
            return int(row[0])
    nome_norm = normalize_key(entry.nome_produto)
    if nome_norm:
        row = reg_conn.execute(
            "SELECT id FROM produto WHERE nome_normalizado = ? LIMIT 1;",
            (nome_norm,),
        ).fetchone()
        if row is not None:
            return int(row[0])
    return None


def import_bulas_to_conteudo_db(
    cache_dir: Path,
    conteudo_db_path: Path,
    regulatorio_db_path: Path | None = None,
) -> BulasImportReport:
    """Processa PDFs do manifesto em cache_dir e grava seções extraídas em conteudo.db."""
    cache_dir = Path(cache_dir)
    conteudo_db_path = Path(conteudo_db_path)
    init_database(conteudo_db_path, "conteudo")

    entries = load_manifest(cache_dir)
    report = BulasImportReport(total_bulas=len(entries))
    if not entries:
        report.cobertura_por_secao = {sec: 0.0 for sec in TARGET_SECTIONS}
        return report

    now_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    found_counts: dict[str, int] = {sec: 0 for sec in TARGET_SECTIONS}

    reg_conn = connect(regulatorio_db_path) if (regulatorio_db_path and regulatorio_db_path.exists()) else None
    cont_conn = connect(conteudo_db_path)
    try:
        with cont_conn:
            for entry in entries:
                pdf_path = cache_dir / entry.arquivo
                if not pdf_path.exists():
                    report.bulas_com_erro += 1
                    report.erros.append(f"PDF ausente no cache: {entry.arquivo}")
                    continue

                produto_id = _resolve_produto_id(entry, reg_conn)
                if produto_id is None:
                    report.bulas_com_erro += 1
                    report.erros.append(f"produto_id não resolvido para {entry.nome_produto}")
                    continue

                try:
                    raw_text = extract_text_from_pdf(pdf_path)
                    sections = extract_rdc47_sections(raw_text)
                except Exception as exc:  # noqa: BLE001
                    report.bulas_com_erro += 1
                    report.erros.append(f"Erro ao extrair {entry.arquivo}: {exc}")
                    continue

                data_doc = entry.data_bula or now_date
                fonte_id = cont_conn.execute(
                    """
                    INSERT INTO fonte (nome, url, data_documento, data_coleta, licenca, observacoes)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        f"Bulário ANVISA — {entry.nome_produto}",
                        entry.url_origem,
                        data_doc,
                        now_date,
                        "RDC 47/2009 — uso informativo com citação da fonte",
                        f"Extração determinística de {entry.arquivo}",
                    ),
                ).lastrowid

                # Substitui extração anterior deste produto/tipo_bula sem duplicar
                cont_conn.execute(
                    "DELETE FROM secao_bula WHERE produto_id = ? AND tipo_bula = ?;",
                    (produto_id, entry.tipo_bula),
                )

                pa_cov: dict[str, bool] = {}
                for sec_key in TARGET_SECTIONS:
                    content = sections.get(sec_key, NOT_EXTRACTED)
                    cont_conn.execute(
                        """
                        INSERT INTO secao_bula (
                            produto_id, numero_registro, tipo_bula, secao, conteudo,
                            hash_conteudo, data_bula, rotulo_origem, fonte_id
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            produto_id,
                            entry.numero_registro,
                            entry.tipo_bula,
                            sec_key,
                            content,
                            _sha256(content),
                            data_doc,
                            "Extraído automaticamente da bula",
                            fonte_id,
                        ),
                    )
                    report.secoes_gravadas += 1
                    is_found = content != NOT_EXTRACTED
                    pa_cov[sec_key] = is_found
                    if is_found:
                        found_counts[sec_key] += 1

                pa_key = entry.principio_ativo or entry.nome_produto
                report.cobertura_por_principio_ativo[pa_key] = pa_cov
                report.bulas_processadas += 1
    finally:
        cont_conn.close()
        if reg_conn is not None:
            reg_conn.close()

    denom = report.bulas_processadas
    report.cobertura_por_secao = {
        sec: (found_counts[sec] * 100.0 / denom) if denom > 0 else 0.0
        for sec in TARGET_SECTIONS
    }
    return report
