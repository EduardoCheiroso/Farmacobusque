"""Normalização de textos, datas, CNPJ e listas da ANVISA."""

from __future__ import annotations

import html
import re
import unicodedata
from datetime import datetime

_WHITESPACE_RE = re.compile(r"\s+")
_DIGITS_RE = re.compile(r"\D+")


def clean_text(value: str | None) -> str | None:
    """Decodifica entidades HTML, remove espaços extras e retorna None se vazio."""
    if value is None:
        return None
    unescaped = html.unescape(value)
    cleaned = _WHITESPACE_RE.sub(" ", unescaped).strip()
    return cleaned if cleaned else None


def normalize_key(value: str | None) -> str:
    """Normaliza texto para chave de busca/deduplicação (sem acentos, minúsculo)."""
    cleaned = clean_text(value)
    if not cleaned:
        return ""
    decomposed = unicodedata.normalize("NFKD", cleaned)
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return _WHITESPACE_RE.sub(" ", ascii_only).strip().lower()


def normalize_cnpj(value: str | None) -> str | None:
    """Mantém apenas dígitos do CNPJ; retorna None se vazio."""
    if not value:
        return None
    digits = _DIGITS_RE.sub("", value)
    return digits if digits else None


def split_csv_list(value: str | None) -> list[str]:
    """Divide listas separadas por vírgula/ponto-e-vírgula, deduplicando por chave normalizada."""
    cleaned = clean_text(value)
    if not cleaned:
        return []
    result: list[str] = []
    seen: set[str] = set()
    for part in cleaned.split(","):
        item = clean_text(part)
        if not item:
            continue
        key = normalize_key(item)
        if key and key not in seen:
            seen.add(key)
            result.append(item)
    return result


def parse_anvisa_date(value: str | None) -> str | None:
    """Converte datas ANVISA (DD/MM/YYYY [HH:MM:SS]) para ISO-8601 quando possível."""
    cleaned = clean_text(value)
    if not cleaned:
        return None
    for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y"):
        try:
            dt = datetime.strptime(cleaned, fmt)
            if fmt == "%d/%m/%Y %H:%M:%S" and (dt.hour or dt.minute or dt.second):
                return dt.strftime("%Y-%m-%d %H:%M:%S")
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return cleaned


def map_categoria_relacao(categoria: str | None) -> str | None:
    """Mapeia DS_TIPO_CATEGORIA_REGULATORIA para 'generico' ou 'similar'."""
    key = normalize_key(categoria)
    if key == "generico":
        return "generico"
    if key == "similar":
        return "similar"
    return None
