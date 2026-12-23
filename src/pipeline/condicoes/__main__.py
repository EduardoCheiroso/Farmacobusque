"""CLI de construção para gerar associações de condições em data/conteudo.db."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.db.connection import check_foreign_keys, check_integrity, connect
from src.pipeline.condicoes.builder import build_condicoes_in_conteudo_db


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Associa condições controladas a princípios ativos em conteudo.db."
    )
    parser.add_argument("--conteudo-db", type=Path, default=Path("data") / "conteudo.db")
    parser.add_argument("--regulatorio-db", type=Path, default=Path("data") / "regulatorio.db")
    args = parser.parse_args(argv)

    report = build_condicoes_in_conteudo_db(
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
