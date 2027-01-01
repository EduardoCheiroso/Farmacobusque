"""Verificador manual de atualizações do aplicativo via GitHub Releases (apenas stdlib)."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

from src.app.version import (
    APP_NAME,
    APP_VERSION,
    GITHUB_RELEASES_API_URL,
    GITHUB_REPO_URL,
)

DEFAULT_TIMEOUT_SECONDS = 8
MAX_RELEASE_NOTES_CHARS = 1200
OFFLINE_OR_ERROR_MESSAGE = (
    "Não foi possível verificar atualizações. Verifique sua conexão com a internet."
)

_VERSION_RE = re.compile(r"^\s*[vV]?(\d+(?:\.\d+)*)")


@dataclass(frozen=True)
class AppUpdateResult:
    """Resultado estruturado da verificação manual de atualização do aplicativo."""

    status: str  # "update_available" | "up_to_date" | "error"
    current_version: str
    message: str
    latest_version: str | None = None
    release_name: str | None = None
    release_notes: str = ""
    html_url: str = ""


def parse_version(version_str: str) -> tuple[int, ...]:
    """Converte uma string de versão (ex.: 'v1.0.1', '1.1', '1.0.0') em tupla numérica."""
    if not isinstance(version_str, str):
        raise ValueError("Versão inválida: esperado texto.")
    match = _VERSION_RE.match(version_str)
    if not match:
        raise ValueError(f"Formato de versão inválido: {version_str!r}")
    parts = tuple(int(p) for p in match.group(1).split("."))
    if not parts:
        raise ValueError(f"Formato de versão inválido: {version_str!r}")
    return parts


def normalize_version_display(version_str: str) -> str:
    """Remove prefixo 'v'/'V' e espaços extras para exibição limpa."""
    cleaned = (version_str or "").strip()
    if cleaned.lower().startswith("v"):
        cleaned = cleaned[1:].strip()
    return cleaned


def compare_versions(version_a: str, version_b: str) -> int:
    """Compara duas versões semânticas. Retorna 1 se a > b, -1 se a < b, 0 se iguais."""
    a = parse_version(version_a)
    b = parse_version(version_b)
    max_len = max(len(a), len(b))
    a_pad = a + (0,) * (max_len - len(a))
    b_pad = b + (0,) * (max_len - len(b))
    if a_pad > b_pad:
        return 1
    if a_pad < b_pad:
        return -1
    return 0


def is_newer_version(latest: str, current: str) -> bool:
    """Retorna True se `latest` for estritamente mais nova que `current`."""
    return compare_versions(latest, current) > 0


def truncate_release_notes(body: str | None, max_chars: int = MAX_RELEASE_NOTES_CHARS) -> str:
    """Trunca notas de release longas preservando leitura limpa."""
    text = (body or "").strip()
    if not text:
        return ""
    if len(text) <= max_chars:
        return text
    cut = text[: max_chars - 3].rstrip()
    return f"{cut}..."


def _default_urlopen(req: urllib.request.Request, timeout: float) -> Any:
    return urllib.request.urlopen(req, timeout=timeout)


def check_for_app_update(
    current_version: str = APP_VERSION,
    api_url: str = GITHUB_RELEASES_API_URL,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    urlopen_fn: Callable[..., Any] = _default_urlopen,
) -> AppUpdateResult:
    """Consulta GitHub Releases sob demanda e compara com a versão atual.

    Nunca deve ser chamada automaticamente na abertura do aplicativo.
    """
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{APP_NAME}/{current_version} (+{GITHUB_REPO_URL})",
    }
    request = urllib.request.Request(api_url, headers=headers, method="GET")

    try:
        with urlopen_fn(request, timeout=timeout) as resp:
            raw = resp.read()
        payload = json.loads(raw.decode("utf-8"))
    except (
        urllib.error.HTTPError,
        urllib.error.URLError,
        TimeoutError,
        OSError,
        ValueError,
        UnicodeDecodeError,
    ):
        return AppUpdateResult(
            status="error",
            current_version=current_version,
            message=OFFLINE_OR_ERROR_MESSAGE,
        )

    if not isinstance(payload, dict):
        return AppUpdateResult(
            status="error",
            current_version=current_version,
            message=OFFLINE_OR_ERROR_MESSAGE,
        )

    tag_name = str(payload.get("tag_name") or "").strip()
    html_url = str(payload.get("html_url") or f"{GITHUB_REPO_URL}/releases").strip()
    release_name = str(payload.get("name") or tag_name).strip() or None
    notes = truncate_release_notes(payload.get("body"))

    if not tag_name or not html_url.startswith(("https://", "http://")):
        return AppUpdateResult(
            status="error",
            current_version=current_version,
            message=OFFLINE_OR_ERROR_MESSAGE,
        )

    try:
        newer = is_newer_version(tag_name, current_version)
    except ValueError:
        return AppUpdateResult(
            status="error",
            current_version=current_version,
            message=OFFLINE_OR_ERROR_MESSAGE,
        )

    latest_clean = normalize_version_display(tag_name)
    current_clean = normalize_version_display(current_version)

    if newer:
        return AppUpdateResult(
            status="update_available",
            current_version=current_clean,
            latest_version=latest_clean,
            release_name=release_name,
            release_notes=notes,
            html_url=html_url,
            message=f"Nova versão disponível: v{latest_clean} (atual: v{current_clean}).",
        )

    return AppUpdateResult(
        status="up_to_date",
        current_version=current_clean,
        latest_version=latest_clean,
        release_name=release_name,
        release_notes=notes,
        html_url=html_url,
        message=f"O {APP_NAME} já está na versão mais recente (v{current_clean}).",
    )
