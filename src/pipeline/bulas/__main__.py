"""CLI de construção para extração de bulas em cache/bulas/ para data/conteudo.db."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.db.connection import check_foreign_keys, check_integrity, connect
from src.pipeline.bulas.builder import import_bulas_to_conteudo_db


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extrai seções RDC 47/2009 de PDFs em cache/bulas/ para conteudo.db."
    )
    parser.add_argument("--cache-dir", type=Path, default=Path("cache") / "bulas")
    parser.add_argument("--conteudo-db", type=Path, default=Path("data") / "conteudo.db")
    parser.add_argument("--regulatorio-db", type=Path, default=Path("data") / "regulatorio.db")
    args = parser.parse_args(argv)

    report = import_bulas_to_conteudo_db(
        cache_dir=args.cache_dir,
        conteudo_db_path=args.conteudo_db,
        regulatorio_db_path=args.regulatorio_db,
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
