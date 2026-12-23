"""Coletor / registrador manual de PDFs de bulas no cache local (pipeline de construção).

Desacoplado da extração devido ao bloqueio Cloudflare 403 em consultas.anvisa.gov.br.
Armazena apenas nomes relativos de arquivos no manifesto (sem caminhos absolutos).
"""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path

from src.pipeline.anvisa.download import BULARIO_BASE_URL

MANIFEST_FILENAME = "manifesto.json"


@dataclass(frozen=True)
class BulaManifestEntry:
    """Metadados de um PDF de bula salvo na pasta de cache local."""

    arquivo: str
    nome_produto: str
    principio_ativo: str
    produto_id: int | None = None
    numero_registro: str | None = None
    data_bula: str | None = None
    url_origem: str = BULARIO_BASE_URL
    tipo_bula: str = "profissional"

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def load_manifest(cache_dir: Path) -> list[BulaManifestEntry]:
    """Carrega manifesto.json da pasta de cache de bulas."""
    manifest_path = Path(cache_dir) / MANIFEST_FILENAME
    if not manifest_path.exists():
        return []
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries: list[BulaManifestEntry] = []
    for item in raw:
        entries.append(
            BulaManifestEntry(
                arquivo=str(item["arquivo"]),
                nome_produto=str(item["nome_produto"]),
                principio_ativo=str(item["principio_ativo"]),
                produto_id=item.get("produto_id"),
                numero_registro=item.get("numero_registro"),
                data_bula=item.get("data_bula"),
                url_origem=str(item.get("url_origem") or BULARIO_BASE_URL),
                tipo_bula=str(item.get("tipo_bula") or "profissional"),
            )
        )
    return entries


def save_manifest(cache_dir: Path, entries: list[BulaManifestEntry]) -> Path:
    """Salva manifesto.json com caminhos estritamente relativos."""
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = cache_dir / MANIFEST_FILENAME
    payload = [e.to_dict() for e in entries]
    manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest_path


def register_bula_pdf(
    cache_dir: Path,
    pdf_source: Path,
    nome_produto: str,
    principio_ativo: str,
    produto_id: int | None = None,
    numero_registro: str | None = None,
    data_bula: str | None = None,
    url_origem: str = BULARIO_BASE_URL,
    tipo_bula: str = "profissional",
) -> BulaManifestEntry:
    """Registra um PDF de bula baixado na pasta de cache e atualiza manifesto.json."""
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    pdf_source = Path(pdf_source)
    if not pdf_source.exists():
        raise FileNotFoundError(f"Arquivo PDF não encontrado: {pdf_source.name}")

    filename = pdf_source.name
    dest_path = cache_dir / filename
    if pdf_source.resolve() != dest_path.resolve():
        shutil.copy2(pdf_source, dest_path)

    entry = BulaManifestEntry(
        arquivo=filename,
        nome_produto=nome_produto.strip(),
        principio_ativo=principio_ativo.strip(),
        produto_id=produto_id,
        numero_registro=numero_registro.strip() if numero_registro else None,
        data_bula=data_bula.strip() if data_bula else None,
        url_origem=(url_origem or BULARIO_BASE_URL).strip(),
        tipo_bula=tipo_bula,
    )

    entries = load_manifest(cache_dir)
    entries = [e for e in entries if e.arquivo != filename]
    entries.append(entry)
    save_manifest(cache_dir, entries)
    return entry
