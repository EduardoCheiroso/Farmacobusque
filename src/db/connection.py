"""Conexão SQLite com foreign_keys habilitadas e utilitários de integridade."""

from __future__ import annotations

import sqlite3
from pathlib import Path


def connect(db_path: Path) -> sqlite3.Connection:
    """Abre conexão SQLite com PRAGMA foreign_keys = ON e row_factory = Row."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def check_integrity(conn: sqlite3.Connection) -> list[str]:
    """Executa PRAGMA integrity_check e retorna a lista de resultados."""
    rows = conn.execute("PRAGMA integrity_check;").fetchall()
    return [row[0] for row in rows]


def check_foreign_keys(conn: sqlite3.Connection) -> list[tuple]:
    """Executa PRAGMA foreign_key_check e retorna eventuais violações."""
    rows = conn.execute("PRAGMA foreign_key_check;").fetchall()
    return [tuple(row) for row in rows]
