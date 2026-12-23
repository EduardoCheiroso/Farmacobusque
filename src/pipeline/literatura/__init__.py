"""Pipeline de construção de literatura científica (PubMed e SciELO, somente build-time)."""

from src.pipeline.literatura.builder import (
    LiteraturaImportReport,
    import_pubmed_for_principios,
    import_scielo_codes,
)
from src.pipeline.literatura.pubmed import (
    MAX_ARTICLES_PER_PA,
    PUBMED_ARTICLE_URL_TEMPLATE,
    PUBMED_EUTILS_BASE,
    PubMedArticleMetadata,
    PubMedClient,
    PubMedConfig,
    RateLimiter,
)
from src.pipeline.literatura.scielo import (
    SCIELO_ARTICLEMETA_URL,
    SciELOArticleMetadata,
    SciELOClient,
    parse_scielo_articlemeta_json,
)

__all__ = [
    "LiteraturaImportReport",
    "MAX_ARTICLES_PER_PA",
    "PUBMED_ARTICLE_URL_TEMPLATE",
    "PUBMED_EUTILS_BASE",
    "PubMedArticleMetadata",
    "PubMedClient",
    "PubMedConfig",
    "RateLimiter",
    "SCIELO_ARTICLEMETA_URL",
    "SciELOArticleMetadata",
    "SciELOClient",
    "import_pubmed_for_principios",
    "import_scielo_codes",
    "parse_scielo_articlemeta_json",
]
