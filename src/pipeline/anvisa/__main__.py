"""Interface de linha de comando para o importador ANVISA."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.db.connection import check_foreign_keys, check_integrity, connect
from src.pipeline.anvisa.download import download_anvisa_csv, load_or_build_metadata
from src.pipeline.anvisa.importer import import_anvisa_csv


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Importa TA_CONSULTA_MEDICAMENTOS.CSV da ANVISA para regulatorio.db."
    )
    parser.add_argument("--csv", type=Path, help="Caminho local do CSV (opcional; usa cache/anvisa).")
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("cache") / "anvisa",
        help="Pasta de cache para o CSV baixado (padrão: cache/anvisa).",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=Path("data") / "regulatorio.db",
        help="Caminho do banco SQLite de destino (padrão: data/regulatorio.db).",
    )
    parser.add_argument("--limit", type=int, default=None, help="Limita quantidade de linhas lidas.")
    parser.add_argument("--force-download", action="store_true", help="Força novo download do CSV.")
    parser.add_argument("--report-json", type=Path, default=None, help="Salva relatório em JSON.")
    args = parser.parse_args(argv)

    if args.csv is not None:
        csv_path = args.csv
        meta = load_or_build_metadata(csv_path)
    else:
        csv_path, meta = download_anvisa_csv(args.cache_dir, force=args.force_download)

    report = import_anvisa_csv(csv_path=csv_path, db_path=args.db, metadata=meta, limit=args.limit)
    print(report.format_summary())

    conn = connect(args.db)
    try:
        integrity = check_integrity(conn)
        fk_errors = check_foreign_keys(conn)
    finally:
        conn.close()

    print(f"PRAGMA integrity_check: {integrity}")
    print(f"PRAGMA foreign_key_check: {len(fk_errors)} erro(s)")

    if args.report_json is not None:
        args.report_json.parent.mkdir(parents=True, exist_ok=True)
        args.report_json.write_text(
            json.dumps(report.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    if integrity != ["ok"] or fk_errors:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
