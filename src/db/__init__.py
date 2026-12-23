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
from src.db.regulatorio_updater import (
    RemoteCheckResult,
    UpdateResult,
    apply_anvisa_csv_update,
    backup_regulatorio_db,
    check_anvisa_remote_update,
    ensure_user_regulatorio_db,
    format_anvisa_date_label,
    get_anvisa_data_label,
    update_regulatorio_from_remote,
)

__all__ = [
    "APP_DIR_NAME",
    "CORE_DB_FILENAMES",
    "MIGRATIONS",
    "RemoteCheckResult",
    "USER_DB_FILENAMES",
    "UpdateResult",
    "apply_anvisa_csv_update",
    "backup_regulatorio_db",
    "check_anvisa_remote_update",
    "check_foreign_keys",
    "check_integrity",
    "connect",
    "ensure_user_databases",
    "ensure_user_regulatorio_db",
    "format_anvisa_date_label",
    "get_all_db_paths",
    "get_anvisa_data_label",
    "get_bundled_data_dir",
    "get_schema_version",
    "get_user_data_dir",
    "get_user_db_paths",
    "init_database",
    "migrate_connection",
    "update_regulatorio_from_remote",
]
