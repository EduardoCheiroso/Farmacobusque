"""Download com cache local e metadados HTTP da fonte aberta da ANVISA."""

from __future__ import annotations

import hashlib
import json
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

ANVISA_CSV_URL = (
    "https://dados.anvisa.gov.br/dados/CONSULTAS/PRODUTOS/TA_CONSULTA_MEDICAMENTOS.CSV"
)
BULARIO_BASE_URL = "https://consultas.anvisa.gov.br/#/bulario/q/"
DEFAULT_CSV_FILENAME = "TA_CONSULTA_MEDICAMENTOS.CSV"
DEFAULT_META_FILENAME = "TA_CONSULTA_MEDICAMENTOS.meta.json"


@dataclass(frozen=True)
class DownloadMetadata:
    """Metadados de origem e cache do CSV oficial da ANVISA."""

    url: str
    data_coleta: str
    etag: str | None = None
    last_modified: str | None = None
    sha256: str | None = None
    content_length: int | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def compute_sha256(file_path: Path) -> str:
    """Calcula SHA-256 de um arquivo em streaming."""
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_http_headers_file(headers_path: Path) -> tuple[str | None, str | None]:
    """Extrai ETag e Last-Modified de um arquivo de cabeçalhos HTTP (ex.: curl -D)."""
    if not headers_path.exists():
        return None, None
    etag: str | None = None
    last_modified: str | None = None
    for line in headers_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        key_lower = key.strip().lower()
        val_clean = val.strip()
        if key_lower == "etag":
            etag = val_clean
        elif key_lower == "last-modified":
            last_modified = val_clean
    return etag, last_modified


def load_or_build_metadata(
    csv_path: Path,
    url: str = ANVISA_CSV_URL,
    headers_path: Path | None = None,
) -> DownloadMetadata:
    """Carrega metadados salvos ao lado do CSV ou gera metadados locais (offline)."""
    meta_path = csv_path.with_suffix(".meta.json")
    if meta_path.exists():
        raw = json.loads(meta_path.read_text(encoding="utf-8"))
        return DownloadMetadata(
            url=raw.get("url", url),
            data_coleta=raw.get("data_coleta", datetime.now(timezone.utc).strftime("%Y-%m-%d")),
            etag=raw.get("etag"),
            last_modified=raw.get("last_modified"),
            sha256=raw.get("sha256"),
            content_length=raw.get("content_length"),
        )

    candidate_headers = headers_path or csv_path.with_suffix(".headers.txt")
    etag, last_modified = parse_http_headers_file(candidate_headers)
    return DownloadMetadata(
        url=url,
        data_coleta=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        etag=etag,
        last_modified=last_modified,
        sha256=compute_sha256(csv_path) if csv_path.exists() else None,
        content_length=csv_path.stat().st_size if csv_path.exists() else None,
    )


def download_anvisa_csv(
    cache_dir: Path,
    url: str = ANVISA_CSV_URL,
    force: bool = False,
    timeout: int = 120,
) -> tuple[Path, DownloadMetadata]:
    """Baixa TA_CONSULTA_MEDICAMENTOS.CSV para cache_dir, reutilizando se já existir."""
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    csv_path = cache_dir / DEFAULT_CSV_FILENAME
    meta_path = cache_dir / DEFAULT_META_FILENAME

    if csv_path.exists() and not force:
        return csv_path, load_or_build_metadata(csv_path, url=url)

    tmp_path = cache_dir / f"{DEFAULT_CSV_FILENAME}.tmp"
    req = urllib.request.Request(url, headers={"User-Agent": "Farmacobusque-Pipeline/1.0"})
    digest = hashlib.sha256()
    total_bytes = 0

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        etag = resp.headers.get("ETag")
        last_modified = resp.headers.get("Last-Modified")
        with tmp_path.open("wb") as out:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
                digest.update(chunk)
                total_bytes += len(chunk)

    tmp_path.replace(csv_path)
    meta = DownloadMetadata(
        url=url,
        data_coleta=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        etag=etag,
        last_modified=last_modified,
        sha256=digest.hexdigest(),
        content_length=total_bytes,
    )
    meta_path.write_text(json.dumps(meta.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return csv_path, meta
