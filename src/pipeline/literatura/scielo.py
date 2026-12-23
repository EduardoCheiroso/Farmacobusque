"""Coletor modular opcional para SciELO ArticleMeta API por código PID (Etapa 9).

Não utiliza scraping de search.scielo.org (bloqueado via HTTP 403 BunnyCDN conforme docs/SOURCES.md).
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

SCIELO_ARTICLEMETA_URL = "https://articlemeta.scielo.org/api/v1/article/"


@dataclass(frozen=True)
class SciELOArticleMetadata:
    """Metadados bibliográficos obtidos da SciELO ArticleMeta API."""

    code: str
    titulo: str
    autores: str
    periodico: str
    ano_publicacao: int | None
    data_publicacao: str | None
    idioma: str | None
    doi: str | None
    licenca: str | None
    url_artigo: str


def parse_scielo_articlemeta_json(raw: dict) -> SciELOArticleMetadata | None:
    """Extrai metadados bibliográficos de um registro JSON da ArticleMeta API."""
    code = str(raw.get("code") or "").strip()
    article = raw.get("article") or {}
    if not code or not isinstance(article, dict):
        return None

    titles = article.get("v12") or []
    titulo = ""
    idioma: str | None = None
    for t in titles:
        if isinstance(t, dict) and t.get("_"):
            titulo = str(t["_"]).strip()
            idioma = str(t.get("l") or "").strip() or None
            if idioma == "pt":
                break
    if not titulo:
        return None

    authors_list: list[str] = []
    for a in article.get("v10") or []:
        if isinstance(a, dict):
            surname = str(a.get("s") or "").strip()
            given = str(a.get("n") or "").strip()
            full = f"{surname}, {given}".strip(", ")
            if full:
                authors_list.append(full)
    autores = "; ".join(authors_list) if authors_list else "não encontrado"

    journal_entries = article.get("v30") or []
    periodico = (
        str(journal_entries[0].get("_")).strip()
        if journal_entries and isinstance(journal_entries[0], dict) and journal_entries[0].get("_")
        else "não encontrado"
    )

    pub_year_raw = raw.get("publication_year")
    try:
        ano = int(pub_year_raw) if pub_year_raw is not None else None
    except (TypeError, ValueError):
        ano = None

    data_pub = str(raw.get("publication_date") or "").strip() or None

    doi = str(raw.get("doi") or "").strip() or None
    if not doi:
        v237 = article.get("v237") or []
        if v237 and isinstance(v237[0], dict) and v237[0].get("_"):
            doi = str(v237[0]["_"]).strip()

    title_meta = raw.get("title") or {}
    v541 = title_meta.get("v541") if isinstance(title_meta, dict) else None
    licenca = None
    if isinstance(v541, list) and v541 and isinstance(v541[0], dict) and v541[0].get("_"):
        licenca = f"CC-{str(v541[0]['_']).strip()}"

    fulltexts = raw.get("fulltexts") or {}
    html_map = fulltexts.get("html") if isinstance(fulltexts, dict) else None
    url_artigo = ""
    if isinstance(html_map, dict) and html_map:
        url_artigo = str(html_map.get("pt") or html_map.get("en") or next(iter(html_map.values()))).strip()
    if not url_artigo:
        url_artigo = f"https://www.scielo.br/scielo.php?script=sci_arttext&pid={code}"

    return SciELOArticleMetadata(
        code=code,
        titulo=titulo,
        autores=autores,
        periodico=periodico,
        ano_publicacao=ano,
        data_publicacao=data_pub,
        idioma=idioma,
        doi=doi,
        licenca=licenca,
        url_artigo=url_artigo,
    )


class SciELOClient:
    """Cliente opcional ArticleMeta API por lista explícita de códigos PID com cache em disco."""

    def __init__(
        self,
        cache_dir: Path,
        collection: str = "scl",
        timeout: float = 20.0,
        opener: Callable[..., object] | None = None,
    ) -> None:
        self.cache_dir = Path(cache_dir) / "scielo"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.collection = collection
        self.timeout = timeout
        self._opener = opener or urllib.request.urlopen
        self.cache_hits = 0
        self.network_calls = 0

    def fetch_article(self, code: str) -> SciELOArticleMetadata | None:
        clean_code = code.strip()
        if not clean_code:
            return None
        safe_name = clean_code.replace("/", "_")
        cache_path = self.cache_dir / f"{self.collection}_{safe_name}.json"

        if cache_path.exists():
            self.cache_hits += 1
            raw = json.loads(cache_path.read_text(encoding="utf-8"))
        else:
            params = urllib.parse.urlencode({"collection": self.collection, "code": clean_code})
            url = f"{SCIELO_ARTICLEMETA_URL}?{params}"
            req = urllib.request.Request(url, headers={"User-Agent": "Farmacobusque/1.0"})
            with self._opener(req, timeout=self.timeout) as resp:
                raw_bytes = resp.read()
            self.network_calls += 1
            raw = json.loads(raw_bytes.decode("utf-8"))
            cache_path.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")

        return parse_scielo_articlemeta_json(raw)
