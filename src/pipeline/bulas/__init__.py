"""Pipeline de construção de bulas (somente build-time, nunca roda no app)."""

from src.pipeline.bulas.builder import BulasImportReport, import_bulas_to_conteudo_db
from src.pipeline.bulas.collector import (
    MANIFEST_FILENAME,
    BulaManifestEntry,
    load_manifest,
    register_bula_pdf,
    save_manifest,
)
from src.pipeline.bulas.extractor import (
    NOT_EXTRACTED,
    SECTION_LABELS,
    TARGET_SECTIONS,
    extract_rdc47_sections,
    extract_text_from_pdf,
)

__all__ = [
    "BulaManifestEntry",
    "BulasImportReport",
    "MANIFEST_FILENAME",
    "NOT_EXTRACTED",
    "SECTION_LABELS",
    "TARGET_SECTIONS",
    "extract_rdc47_sections",
    "extract_text_from_pdf",
    "import_bulas_to_conteudo_db",
    "load_manifest",
    "register_bula_pdf",
    "save_manifest",
]
