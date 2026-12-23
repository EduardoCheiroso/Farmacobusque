"""Pipeline de importação dos dados abertos da ANVISA (Etapa 4)."""

from src.pipeline.anvisa.download import (
    ANVISA_CSV_URL,
    BULARIO_BASE_URL,
    DownloadMetadata,
    download_anvisa_csv,
    load_or_build_metadata,
)
from src.pipeline.anvisa.importer import (
    REQUIRED_COLUMNS,
    ImportReport,
    RejectedRow,
    SchemaValidationError,
    import_anvisa_csv,
    validate_csv_columns,
)
from src.pipeline.anvisa.normalize import (
    clean_text,
    map_categoria_relacao,
    normalize_cnpj,
    normalize_key,
    parse_anvisa_date,
    split_csv_list,
)

__all__ = [
    "ANVISA_CSV_URL",
    "BULARIO_BASE_URL",
    "DownloadMetadata",
    "ImportReport",
    "REQUIRED_COLUMNS",
    "RejectedRow",
    "SchemaValidationError",
    "clean_text",
    "download_anvisa_csv",
    "import_anvisa_csv",
    "load_or_build_metadata",
    "map_categoria_relacao",
    "normalize_cnpj",
    "normalize_key",
    "parse_anvisa_date",
    "split_csv_list",
    "validate_csv_columns",
]
