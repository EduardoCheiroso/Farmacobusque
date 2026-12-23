"""Extrator determinístico de seções de bulas conforme a RDC 47/2009 (sem IA generativa)."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from pypdf import PdfReader

NOT_EXTRACTED = "não extraído"

TARGET_SECTIONS: tuple[str, ...] = (
    "indicacoes",
    "caracteristicas_farmacologicas",
    "contraindicacoes",
    "advertencias_precaucoes",
    "interacoes_medicamentosas",
    "reacoes_adversas",
)

SECTION_LABELS: dict[str, str] = {
    "indicacoes": "Indicações",
    "caracteristicas_farmacologicas": "Características farmacológicas (mecanismo de ação)",
    "contraindicacoes": "Contraindicações",
    "advertencias_precaucoes": "Advertências e precauções",
    "interacoes_medicamentosas": "Interações medicamentosas",
    "reacoes_adversas": "Reações adversas",
}

# Cabeçalhos padronizados da RDC 47/2009 (Anexo I — Bula Profissional)
_HEADING_PATTERNS: list[tuple[str | None, re.Pattern[str]]] = [
    # Seções alvo (6)
    ("indicacoes", re.compile(r"^(?:1\s*[\.\-\)]\s*)?indicacoes\b")),
    (
        "caracteristicas_farmacologicas",
        re.compile(r"^(?:3\s*[\.\-\)]\s*)?caracteristicas\s+farmacologicas\b"),
    ),
    ("contraindicacoes", re.compile(r"^(?:4\s*[\.\-\)]\s*)?contra[\s\-]*indicacoes\b")),
    (
        "advertencias_precaucoes",
        re.compile(r"^(?:5\s*[\.\-\)]\s*)?advertencias\s+e\s+precaucoes\b"),
    ),
    (
        "interacoes_medicamentosas",
        re.compile(r"^(?:6\s*[\.\-\)]\s*)?interacoes\s+medicamentosas\b"),
    ),
    ("reacoes_adversas", re.compile(r"^(?:9\s*[\.\-\)]\s*)?reacoes\s+adversas\b")),
    # Seções explicitamente ignoradas / delimitadoras (incluindo POSOLOGIA — Regra 12!)
    (None, re.compile(r"^(?:2\s*[\.\-\)]\s*)?resultados\s+de\s+eficacia\b")),
    (None, re.compile(r"^(?:7\s*[\.\-\)]\s*)?cuidados\s+de\s+armazenamento\b")),
    (None, re.compile(r"^(?:8\s*[\.\-\)]\s*)?posologia\b")),
    (None, re.compile(r"^(?:8\s*[\.\-\)]\s*)?modo\s+de\s+usar\b")),
    (None, re.compile(r"^(?:10\s*[\.\-\)]\s*)?superdose\b")),
    (None, re.compile(r"^dizeres\s+legais\b")),
    (None, re.compile(r"^identificacao\s+do\s+medicamento\b")),
    (None, re.compile(r"^composicao\b")),
    (None, re.compile(r"^informacoes\s+tecnicas\s+aos\s+profissionais\b")),
]

_WS_RE = re.compile(r"[ \t]+")


def _norm_heading(line: str) -> str:
    decomposed = unicodedata.normalize("NFKD", line)
    no_acc = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return _WS_RE.sub(" ", no_acc).strip().lower()


def _match_heading(line: str) -> tuple[bool, str | None]:
    """Verifica se a linha é um cabeçalho de seção da RDC 47/2009.

    Retorna (eh_cabecalho, chave_secao_ou_None_se_ignorada).
    """
    stripped = line.strip()
    if not stripped or len(stripped) > 100:
        return False, None
    norm = _norm_heading(stripped)
    for section_key, pattern in _HEADING_PATTERNS:
        if pattern.search(norm):
            return True, section_key
    return False, None


def extract_text_from_pdf(pdf_path: Path) -> str:
    """Extrai texto bruto de um PDF de bula usando pypdf."""
    reader = PdfReader(str(Path(pdf_path)))
    pages: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            pages.append(text)
    return "\n".join(pages)


def extract_rdc47_sections(raw_text: str) -> dict[str, str]:
    """Extrai determinísticamente as 6 seções permitidas da RDC 47/2009.

    - Nunca extrai posologia (seção 8 é descartada).
    - Seções ausentes recebem exatamente 'não extraído'.
    """
    buffers: dict[str, list[str]] = {sec: [] for sec in TARGET_SECTIONS}
    current_section: str | None = None

    for raw_line in (raw_text or "").splitlines():
        line = _WS_RE.sub(" ", raw_line).strip()
        if not line:
            if current_section is not None and buffers[current_section]:
                buffers[current_section].append("")
            continue

        is_heading, matched_key = _match_heading(line)
        if is_heading:
            current_section = matched_key
            continue

        if current_section is not None:
            buffers[current_section].append(line)

    result: dict[str, str] = {}
    for sec in TARGET_SECTIONS:
        joined = "\n".join(buffers[sec]).strip()
        # Colapsa múltiplas quebras de linha vazias
        cleaned = re.sub(r"\n{3,}", "\n\n", joined).strip()
        result[sec] = cleaned if cleaned else NOT_EXTRACTED
    return result
