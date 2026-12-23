"""Leitura somente-leitura de seções de bula em conteudo.db para a interface (Etapa 8)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from src.db.connection import connect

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
