"""Camada de banco de dados SQLite (5 bancos e migrações versionadas)."""

from src.db.connection import check_foreign_keys, check_integrity, connect
from src.db.migrations import (
    MIGRATIONS,
    ensure_user_databases,
    get_schema_version,
    init_database,
    migrate_connection,
)
from src.db.paths import (
    APP_DIR_NAME,
    CORE_DB_FILENAMES,
    USER_DB_FILENAMES,
    get_all_db_paths,
    get_bundled_data_dir,
    get_user_data_dir,
    get_user_db_paths,
)

__all__ = [
    "APP_DIR_NAME",
    "CORE_DB_FILENAMES",
    "MIGRATIONS",
    "USER_DB_FILENAMES",
    "check_foreign_keys",
    "check_integrity",
    "connect",
    "ensure_user_databases",
    "get_all_db_paths",
    "get_bundled_data_dir",
    "get_schema_version",
    "get_user_data_dir",
    "get_user_db_paths",
    "init_database",
    "migrate_connection",
]
