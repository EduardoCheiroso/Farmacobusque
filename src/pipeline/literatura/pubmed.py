"""Coletor PubMed (NCBI E-utilities) com rate limit, cache em disco e sem abstracts (Etapa 9)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

PUBMED_EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
PUBMED_ARTICLE_URL_TEMPLATE = "https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
MAX_ARTICLES_PER_PA = 20

_YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")


@dataclass(frozen=True)
class PubMedConfig:
    """Configuração do cliente E-utilities sem dados pessoais hardcoded."""

    tool: str = "Farmacobusque"
    email: str = "contato@example.invalid"
    api_key: str | None = None
    timeout: float = 20.0

    @classmethod
    def from_env(cls) -> PubMedConfig:
        return cls(
            tool=os.environ.get("PUBMED_TOOL", "Farmacobusque").strip() or "Farmacobusque",
            email=os.environ.get("PUBMED_EMAIL", "contato@example.invalid").strip()
            or "contato@example.invalid",
            api_key=(os.environ.get("PUBMED_API_KEY") or "").strip() or None,
        )

    @property
    def max_requests_per_second(self) -> float:
        return 10.0 if self.api_key else 3.0


@dataclass(frozen=True)
class PubMedArticleMetadata:
    """Metadados bibliográficos públicos do PubMed (sem resumo/abstract)."""

    pmid: str
    titulo: str
    autores: str
    periodico: str
    ano_publicacao: int | None
    data_publicacao: str | None
    idioma: str | None
    doi: str | None
    url_artigo: str


class RateLimiter:
    """Controla estritamente o intervalo mínimo entre requisições HTTP."""

    def __init__(
        self,
        max_rps: float,
        clock_fn: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._min_interval = 1.0 / max(max_rps, 0.1)
        self._clock = clock_fn
        self._sleep = sleep_fn
        self._last_call: float | None = None

    def wait(self) -> None:
        now = self._clock()
        if self._last_call is not None:
            elapsed = now - self._last_call
            remaining = self._min_interval - elapsed
            if remaining > 0:
                self._sleep(remaining)
        self._last_call = self._clock()


class PubMedClient:
    """Cliente PubMed E-utilities (esearch + esummary) com cache em disco."""

    def __init__(
        self,
        cache_dir: Path,
        config: PubMedConfig | None = None,
        opener: Callable[..., object] | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.cache_dir = Path(cache_dir) / "pubmed"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.config = config or PubMedConfig.from_env()
        self._opener = opener or urllib.request.urlopen
        self._limiter = RateLimiter(self.config.max_requests_per_second, sleep_fn=sleep_fn)
        self.cache_hits = 0
        self.network_calls = 0

    def _cache_file(self, endpoint: str, key_payload: str) -> Path:
        digest = hashlib.sha256(f"{endpoint}:{key_payload}".encode("utf-8")).hexdigest()[:24]
        return self.cache_dir / f"{endpoint}_{digest}.json"

    def _request_json(self, endpoint: str, params: dict[str, str]) -> dict:
        # Chave de cache ignora api_key para não gravar segredo nem quebrar reutilização
        cache_key = json.dumps(
            {k: v for k, v in sorted(params.items()) if k != "api_key"},
            ensure_ascii=False,
        )
        cache_path = self._cache_file(endpoint, cache_key)
        if cache_path.exists():
            self.cache_hits += 1
            return json.loads(cache_path.read_text(encoding="utf-8"))

        full_params = dict(params)
        full_params["tool"] = self.config.tool
        full_params["email"] = self.config.email
        if self.config.api_key:
            full_params["api_key"] = self.config.api_key

        query_string = urllib.parse.urlencode(full_params)
        url = f"{PUBMED_EUTILS_BASE}/{endpoint}?{query_string}"
        req = urllib.request.Request(url, headers={"User-Agent": f"{self.config.tool}/1.0"})

        self._limiter.wait()
        with self._opener(req, timeout=self.config.timeout) as resp:
            raw_bytes = resp.read()
        self.network_calls += 1

        data = json.loads(raw_bytes.decode("utf-8"))
        cache_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return data

    def search_pmids(self, term: str, max_results: int = MAX_ARTICLES_PER_PA) -> list[str]:
        """Busca até max_results (teto 20) PMIDs priorizando Review / Systematic Review."""
        capped = max(1, min(int(max_results), MAX_ARTICLES_PER_PA))
        clean_term = term.strip()
        if not clean_term:
            return []

        pmids: list[str] = []
        seen: set[str] = set()

        # 1. Prioriza revisões e revisões sistemáticas
        review_query = (
            f'("{clean_term}"[Title/Abstract] OR "{clean_term}"[MeSH Terms]) '
            f'AND ("Review"[Publication Type] OR "Systematic Review"[Publication Type])'
        )
        review_data = self._request_json(
            "esearch.fcgi",
            {
                "db": "pubmed",
                "term": review_query,
                "retmax": str(capped),
                "retmode": "json",
                "sort": "relevance",
            },
        )
        for pmid in review_data.get("esearchresult", {}).get("idlist", []):
            pid = str(pmid).strip()
            if pid and pid not in seen:
                seen.add(pid)
                pmids.append(pid)
                if len(pmids) >= capped:
                    return pmids

        # 2. Complementa com busca geral se não atingiu o limite
        if len(pmids) < capped:
            general_query = f'"{clean_term}"[Title/Abstract] OR "{clean_term}"[MeSH Terms]'
            gen_data = self._request_json(
                "esearch.fcgi",
                {
                    "db": "pubmed",
                    "term": general_query,
                    "retmax": str(capped),
                    "retmode": "json",
                    "sort": "relevance",
                },
            )
            for pmid in gen_data.get("esearchresult", {}).get("idlist", []):
                pid = str(pmid).strip()
                if pid and pid not in seen:
                    seen.add(pid)
                    pmids.append(pid)
                    if len(pmids) >= capped:
                        break

        return pmids[:capped]

    def fetch_summaries(self, pmids: list[str]) -> list[PubMedArticleMetadata]:
        """Obtém apenas metadados bibliográficos via esummary.fcgi (nunca baixa abstracts)."""
        clean_ids = [str(p).strip() for p in pmids if str(p).strip()][:MAX_ARTICLES_PER_PA]
        if not clean_ids:
            return []

        data = self._request_json(
            "esummary.fcgi",
            {
                "db": "pubmed",
                "id": ",".join(clean_ids),
                "retmode": "json",
            },
        )
        result_block = data.get("result", {})
        articles: list[PubMedArticleMetadata] = []

        for pmid in clean_ids:
            item = result_block.get(pmid)
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            if not title:
                continue

            authors_list = [
                str(a.get("name", "")).strip()
                for a in (item.get("authors") or [])
                if isinstance(a, dict) and a.get("name")
            ]
            autores = "; ".join(authors_list) if authors_list else "não encontrado"
            periodico = str(item.get("fulljournalname") or item.get("source") or "não encontrado").strip()
            pubdate = str(item.get("pubdate") or "").strip() or None
            ano = _extract_year(pubdate) or _extract_year(str(item.get("sortpubdate") or ""))
            langs = item.get("lang") or []
            idioma = str(langs[0]).strip() if isinstance(langs, list) and langs else None

            doi: str | None = None
            for aid in item.get("articleids") or []:
                if isinstance(aid, dict) and aid.get("idtype") == "doi" and aid.get("value"):
                    doi = str(aid["value"]).strip()
                    break

            articles.append(
                PubMedArticleMetadata(
                    pmid=pmid,
                    titulo=title,
                    autores=autores,
                    periodico=periodico,
                    ano_publicacao=ano,
                    data_publicacao=pubdate,
                    idioma=idioma,
                    doi=doi,
                    url_artigo=PUBMED_ARTICLE_URL_TEMPLATE.format(pmid=pmid),
                )
            )
        return articles


def _extract_year(text: str | None) -> int | None:
    if not text:
        return None
    match = _YEAR_RE.search(text)
    return int(match.group(0)) if match else None
