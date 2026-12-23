"""Construtor da camada de literatura científica em conteudo.db (Etapa 9)."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from src.db.connection import connect
from src.db.migrations import init_database
from src.pipeline.literatura.pubmed import (
    MAX_ARTICLES_PER_PA,
    PUBMED_EUTILS_BASE,
    PubMedClient,
    PubMedConfig,
)
from src.pipeline.literatura.scielo import SCIELO_ARTICLEMETA_URL, SciELOClient


@dataclass
class LiteraturaImportReport:
    """Relatório de coleta e gravação de metadados científicos em conteudo.db."""

    principios_processados: int = 0
    artigos_gravados: int = 0
    pubmed_gravados: int = 0
    scielo_gravados: int = 0
    cache_hits: int = 0
    network_calls: int = 0
    erros: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def format_summary(self) -> str:
        lines = [
            f"Princípios ativos processados: {self.principios_processados}",
            f"Artigos gravados: {self.artigos_gravados} (PubMed={self.pubmed_gravados}, SciELO={self.scielo_gravados})",
            f"Cache hits: {self.cache_hits} | Chamadas de rede: {self.network_calls}",
        ]
        if self.erros:
            lines.append(f"Erros ({len(self.erros)}):")
            for err in self.erros:
                lines.append(f"  - {err}")
        return "\n".join(lines)


def import_pubmed_for_principios(
    principios: list[tuple[int, str]],
    conteudo_db_path: Path,
    cache_dir: Path,
    config: PubMedConfig | None = None,
    max_per_pa: int = MAX_ARTICLES_PER_PA,
    opener: Callable[..., object] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> LiteraturaImportReport:
    """Coleta metadados bibliográficos do PubMed (máx. 20/PA, sem abstracts) em conteudo.db."""
    conteudo_db_path = Path(conteudo_db_path)
    init_database(conteudo_db_path, "conteudo")

    capped = max(1, min(int(max_per_pa), MAX_ARTICLES_PER_PA))
    client = PubMedClient(cache_dir=cache_dir, config=config, opener=opener, sleep_fn=sleep_fn)
    report = LiteraturaImportReport()
    now_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    conn = connect(conteudo_db_path)
    try:
        with conn:
            fonte_id = conn.execute(
                """
                INSERT INTO fonte (nome, url, data_documento, data_coleta, licenca, observacoes)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    "PubMed (NCBI E-utilities)",
                    f"{PUBMED_EUTILS_BASE}/",
                    now_date,
                    now_date,
                    "Metadados bibliográficos públicos NCBI (sem armazenamento de resumos/abstracts)",
                    f"Coleta limitada a até {capped} artigos/princípio ativo priorizando revisões",
                ),
            ).lastrowid

            for pa_id, pa_nome in principios:
                try:
                    pmids = client.search_pmids(pa_nome, max_results=capped)
                    summaries = client.fetch_summaries(pmids)
                except Exception as exc:  # noqa: BLE001
                    report.erros.append(f"PubMed ({pa_nome}): {exc}")
                    continue

                conn.execute(
                    "DELETE FROM artigo WHERE principio_ativo_id = ? AND base_origem = 'pubmed';",
                    (pa_id,),
                )
                for art in summaries[:capped]:
                    conn.execute(
                        """
                        INSERT INTO artigo (
                            principio_ativo_id, produto_id, base_origem, identificador_externo,
                            doi, titulo, autores, periodico, ano_publicacao, data_publicacao,
                            idioma, resumo, licenca, url_artigo, rotulo_origem, fonte_id
                        ) VALUES (?, NULL, 'pubmed', ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?)
                        """,
                        (
                            pa_id,
                            art.pmid,
                            art.doi,
                            art.titulo,
                            art.autores,
                            art.periodico,
                            art.ano_publicacao,
                            art.data_publicacao,
                            art.idioma,
                            "Metadados públicos NCBI (sem resumo)",
                            art.url_artigo,
                            "Estudado na literatura",
                            fonte_id,
                        ),
                    )
                    report.artigos_gravados += 1
                    report.pubmed_gravados += 1

                report.principios_processados += 1
    finally:
        conn.close()

    report.cache_hits = client.cache_hits
    report.network_calls = client.network_calls
    return report


def import_scielo_codes(
    pa_codes: list[tuple[int, list[str]]],
    conteudo_db_path: Path,
    cache_dir: Path,
    collection: str = "scl",
    opener: Callable[..., object] | None = None,
) -> LiteraturaImportReport:
    """Coleta opcional de artigos SciELO via ArticleMeta API por lista explícita de PIDs."""
    conteudo_db_path = Path(conteudo_db_path)
    init_database(conteudo_db_path, "conteudo")

    client = SciELOClient(cache_dir=cache_dir, collection=collection, opener=opener)
    report = LiteraturaImportReport()
    now_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    conn = connect(conteudo_db_path)
    try:
        with conn:
            fonte_id = conn.execute(
                """
                INSERT INTO fonte (nome, url, data_documento, data_coleta, licenca, observacoes)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    "SciELO ArticleMeta API",
                    SCIELO_ARTICLEMETA_URL,
                    now_date,
                    now_date,
                    "CC-BY (conforme metadado individual do periódico)",
                    f"Coleta por lista explícita de códigos PID (coleção={collection})",
                ),
            ).lastrowid

            for pa_id, codes in pa_codes:
                conn.execute(
                    "DELETE FROM artigo WHERE principio_ativo_id = ? AND base_origem = 'scielo';",
                    (pa_id,),
                )
                for code in codes[:MAX_ARTICLES_PER_PA]:
                    try:
                        art = client.fetch_article(code)
                    except Exception as exc:  # noqa: BLE001
                        report.erros.append(f"SciELO ({code}): {exc}")
                        continue
                    if art is None:
                        continue
                    conn.execute(
                        """
                        INSERT INTO artigo (
                            principio_ativo_id, produto_id, base_origem, identificador_externo,
                            doi, titulo, autores, periodico, ano_publicacao, data_publicacao,
                            idioma, resumo, licenca, url_artigo, rotulo_origem, fonte_id
                        ) VALUES (?, NULL, 'scielo', ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?)
                        """,
                        (
                            pa_id,
                            art.code,
                            art.doi,
                            art.titulo,
                            art.autores,
                            art.periodico,
                            art.ano_publicacao,
                            art.data_publicacao,
                            art.idioma,
                            art.licenca or "CC-BY",
                            art.url_artigo,
                            "Estudado na literatura",
                            fonte_id,
                        ),
                    )
                    report.artigos_gravados += 1
                    report.scielo_gravados += 1
                report.principios_processados += 1
    finally:
        conn.close()

    report.cache_hits = client.cache_hits
    report.network_calls = client.network_calls
    return report
