"""CLI de construção para coletar literatura do PubMed para data/conteudo.db."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.db.connection import check_foreign_keys, check_integrity, connect
from src.pipeline.literatura.builder import import_pubmed_for_principios
from src.pipeline.literatura.pubmed import MAX_ARTICLES_PER_PA, PubMedConfig


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Coleta metadados bibliográficos do PubMed para data/conteudo.db."
    )
    parser.add_argument("--regulatorio-db", type=Path, default=Path("data") / "regulatorio.db")
    parser.add_argument("--conteudo-db", type=Path, default=Path("data") / "conteudo.db")
    parser.add_argument("--cache-dir", type=Path, default=Path("cache") / "literatura")
    parser.add_argument("--limit-pa", type=int, default=10, help="Limite de princípios ativos a consultar.")
    parser.add_argument("--max-per-pa", type=int, default=MAX_ARTICLES_PER_PA)
    args = parser.parse_args(argv)

    reg_conn = connect(args.regulatorio_db)
    try:
        rows = reg_conn.execute(
            "SELECT id, nome FROM principio_ativo ORDER BY id LIMIT ?;",
            (args.limit_pa,),
        ).fetchall()
        principios = [(int(r["id"]), str(r["nome"])) for r in rows]
    finally:
        reg_conn.close()

    report = import_pubmed_for_principios(
        principios=principios,
        conteudo_db_path=args.conteudo_db,
        cache_dir=args.cache_dir,
        config=PubMedConfig.from_env(),
        max_per_pa=args.max_per_pa,
    )
    print(report.format_summary())

    conn = connect(args.conteudo_db)
    try:
        integrity = check_integrity(conn)
        fk_errors = check_foreign_keys(conn)
    finally:
        conn.close()

    print(f"PRAGMA integrity_check: {integrity}")
    print(f"PRAGMA foreign_key_check: {len(fk_errors)} erro(s)")
    return 0 if integrity == ["ok"] and not fk_errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
