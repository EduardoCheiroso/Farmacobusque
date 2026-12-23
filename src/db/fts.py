"""Manutenção do índice SQLite FTS5 em regulatorio.db (Etapa 7)."""

from __future__ import annotations

import sqlite3


def rebuild_fts_index(conn: sqlite3.Connection) -> int:
    """Reconstrói integralmente produto_fts a partir das tabelas normalizadas."""
    conn.execute("DELETE FROM produto_fts;")
    conn.execute(
        """
        INSERT INTO produto_fts (
            produto_id,
            nome_comercial,
            principio_ativo,
            sinonimos,
            fabricante,
            numero_registro
        )
        SELECT
            p.id,
            COALESCE(p.nome_comercial, ''),
            COALESCE(p.principio_ativo_texto, ''),
            COALESCE(
                (SELECT group_concat(s.termo, ' ')
                 FROM sinonimo s
                 WHERE s.principio_ativo_id = p.principio_ativo_id),
                ''
            ),
            COALESCE(f.razao_social, ''),
            COALESCE(
                (SELECT group_concat(r.numero_registro, ' ')
                 FROM registro r
                 WHERE r.produto_id = p.id),
                ''
            )
        FROM produto p
        LEFT JOIN fabricante f ON f.id = p.fabricante_id;
        """
    )
    row = conn.execute("SELECT COUNT(*) FROM produto_fts;").fetchone()
    return int(row[0])


def ensure_fts_populated(conn: sqlite3.Connection) -> int:
    """Garante que produto_fts esteja populado se houver produtos cadastrados (checagem O(1))."""
    has_prod = conn.execute("SELECT 1 FROM produto LIMIT 1;").fetchone()
    if has_prod is None:
        return 0
    has_fts = conn.execute("SELECT 1 FROM produto_fts LIMIT 1;").fetchone()
    if has_fts is None:
        return rebuild_fts_index(conn)
    return 1
