"""Testes unitários 100% offline para versionamento, verificador GitHub e UI de atualizações."""

from __future__ import annotations

import io
import json
import os
import sys
import urllib.error
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtGui import QDesktopServices  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from src.app.main_window import MainWindow  # noqa: E402
from src.app.updater import (  # noqa: E402
    DEFAULT_TIMEOUT_SECONDS,
    MAX_RELEASE_NOTES_CHARS,
    OFFLINE_OR_ERROR_MESSAGE,
    AppUpdateResult,
    check_for_app_update,
    compare_versions,
    is_newer_version,
    parse_version,
    truncate_release_notes,
)
from src.app.version import (  # noqa: E402
    APP_VERSION,
    GITHUB_RELEASES_API_URL,
    GITHUB_REPO,
    GITHUB_REPO_URL,
)
from src.pipeline.anvisa import ANVISA_CSV_URL, DownloadMetadata, import_anvisa_csv  # noqa: E402

FIXTURE_CSV = Path(__file__).resolve().parent / "fixtures" / "anvisa_sample.csv"


class _FakeResponse:
    def __init__(self, payload: bytes) -> None:
        self._buf = io.BytesIO(payload)

    def read(self) -> bytes:
        return self._buf.read()

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *_args: object) -> None:
        return None


def _get_app() -> QApplication:
    app = QApplication.instance()
    if isinstance(app, QApplication):
        return app
    return QApplication([])


def _build_fixture_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "regulatorio.db"
    meta = DownloadMetadata(
        url=ANVISA_CSV_URL,
        data_coleta="2026-12-23",
        etag='"etag-updater-test"',
        last_modified="Wed, 23 Dec 2026 10:01:39 GMT",
    )
    import_anvisa_csv(csv_path=FIXTURE_CSV, db_path=db_path, metadata=meta)
    return db_path


def test_version_constants() -> None:
    assert APP_VERSION == "1.0.0"
    assert GITHUB_REPO == "EduardoCheiroso/Farmacobusque"
    assert GITHUB_REPO_URL == "https://github.com/EduardoCheiroso/Farmacobusque"
    assert GITHUB_RELEASES_API_URL == (
        "https://api.github.com/repos/EduardoCheiroso/Farmacobusque/releases/latest"
    )


@pytest.mark.parametrize(
    ("latest", "current", "expected"),
    [
        ("v1.0.1", "1.0.0", True),
        ("v1.1", "v1.0", True),
        ("v1.1", "1.0.0", True),
        ("v1.0.10", "v1.0.2", True),
        ("2.0.0", "1.9.9", True),
        ("v1.0.0", "1.0.0", False),
        ("v1.0", "1.0.0", False),
        ("1.0.0", "v1.0.1", False),
        ("V1.2.0", "1.1.9", True),
    ],
)
def test_semantic_version_comparison(latest: str, current: str, expected: bool) -> None:
    assert is_newer_version(latest, current) is expected


def test_parse_and_compare_invalid_versions() -> None:
    assert parse_version("v1.2.3") == (1, 2, 3)
    assert compare_versions("v1.0", "1.0.0") == 0
    with pytest.raises(ValueError):
        parse_version("sem-numero")
    with pytest.raises(ValueError):
        parse_version("")


def test_check_for_app_update_available_and_truncates_notes() -> None:
    captured: dict[str, object] = {}
    long_body = "Novidade importante. " * 120

    def _fake_urlopen(req, timeout):  # noqa: ANN001, ANN202
        captured["url"] = req.full_url
        captured["user_agent"] = req.get_header("User-agent")
        captured["timeout"] = timeout
        data = {
            "tag_name": "v1.1.0",
            "name": "Farmacobusque v1.1.0",
            "body": long_body,
            "html_url": "https://github.com/EduardoCheiroso/Farmacobusque/releases/tag/v1.1.0",
        }
        return _FakeResponse(json.dumps(data).encode("utf-8"))

    res = check_for_app_update(current_version="1.0.0", urlopen_fn=_fake_urlopen)

    assert captured["url"] == GITHUB_RELEASES_API_URL
    assert "Farmacobusque/1.0.0" in str(captured["user_agent"])
    assert captured["timeout"] == DEFAULT_TIMEOUT_SECONDS
    assert res.status == "update_available"
    assert res.current_version == "1.0.0"
    assert res.latest_version == "1.1.0"
    assert res.html_url == "https://github.com/EduardoCheiroso/Farmacobusque/releases/tag/v1.1.0"
    assert len(res.release_notes) <= MAX_RELEASE_NOTES_CHARS
    assert res.release_notes.endswith("...")
    assert truncate_release_notes("curto") == "curto"


def test_check_for_app_update_up_to_date() -> None:
    def _fake_urlopen(_req, timeout):  # noqa: ANN001, ANN202
        data = {
            "tag_name": "v1.0.0",
            "name": "Farmacobusque v1.0.0",
            "body": "Lançamento inicial",
            "html_url": "https://github.com/EduardoCheiroso/Farmacobusque/releases/tag/v1.0.0",
        }
        return _FakeResponse(json.dumps(data).encode("utf-8"))

    res = check_for_app_update(current_version="1.0.0", urlopen_fn=_fake_urlopen)
    assert res.status == "up_to_date"
    assert res.latest_version == "1.0.0"
    assert "mais recente" in res.message.lower()


@pytest.mark.parametrize(
    "exc",
    [
        urllib.error.URLError("offline"),
        TimeoutError("timed out"),
        urllib.error.HTTPError(
            GITHUB_RELEASES_API_URL, 404, "Not Found", hdrs=None, fp=None
        ),
        urllib.error.HTTPError(
            GITHUB_RELEASES_API_URL, 500, "Server Error", hdrs=None, fp=None
        ),
    ],
)
def test_check_for_app_update_offline_and_http_errors(exc: Exception) -> None:
    def _failing_urlopen(_req, timeout):  # noqa: ANN001, ANN202
        raise exc

    res = check_for_app_update(current_version="1.0.0", urlopen_fn=_failing_urlopen)
    assert res.status == "error"
    assert res.message == OFFLINE_OR_ERROR_MESSAGE


def test_check_for_app_update_invalid_json_payload() -> None:
    def _bad_json(_req, timeout):  # noqa: ANN001, ANN202
        return _FakeResponse(b"{not-valid-json")

    res = check_for_app_update(current_version="1.0.0", urlopen_fn=_bad_json)
    assert res.status == "error"
    assert res.message == OFFLINE_OR_ERROR_MESSAGE


def test_mainwindow_manual_app_update_button_and_dialog(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Garante botão na aba Configurações, nunca auto-roda ao abrir, e abre diálogo de nova versão."""
    app = _get_app()
    db_path = _build_fixture_db(tmp_path)
    calls: list[str] = []

    def _fake_check(current_version: str = APP_VERSION) -> AppUpdateResult:
        calls.append(current_version)
        return AppUpdateResult(
            status="update_available",
            current_version=current_version,
            latest_version="1.1.0",
            release_name="v1.1.0",
            release_notes="- Melhorias de interface\n- Correções menores",
            html_url="https://github.com/EduardoCheiroso/Farmacobusque/releases/tag/v1.1.0",
            message="Nova versão disponível: v1.1.0 (atual: v1.0.0).",
        )

    window = MainWindow(regulatorio_db_path=db_path, app_update_fn=_fake_check)
    app.processEvents()

    # NUNCA consulta automaticamente ao abrir o app
    assert calls == []
    assert window._app_update_worker is None

    # Botão existe na aba Configurações separado do botão Atualizar do rodapé
    assert window.check_app_update_button.text() == "Verificar atualizações do aplicativo"
    assert window.update_button.text() == "Atualizar"
    assert APP_VERSION in window.app_version_label.text()

    # Acionamento manual em thread separada
    window.trigger_app_update_check()
    assert window._app_update_worker is not None
    window._app_update_worker.wait(5000)
    app.processEvents()

    assert calls == [APP_VERSION]
    assert window.check_app_update_button.isEnabled()
    assert "v1.1.0" in window.app_update_status_label.text()
    assert window._app_update_dialog is not None
    assert "Melhorias de interface" in window._app_update_dialog.notes_view.toPlainText()
    assert window._app_update_dialog.download_button.text() == "Baixar no GitHub"

    opened_urls: list[str] = []
    monkeypatch.setattr(
        QDesktopServices,
        "openUrl",
        lambda url: opened_urls.append(url.toString()) or True,
    )
    window._app_update_dialog.download_button.click()
    app.processEvents()
    assert opened_urls == [
        "https://github.com/EduardoCheiroso/Farmacobusque/releases/tag/v1.1.0"
    ]

    window.close()
    app.processEvents()
