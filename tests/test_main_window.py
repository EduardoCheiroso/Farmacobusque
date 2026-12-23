"""Testes automatizados offline da janela principal PySide6 (Etapa 6)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtGui import QDesktopServices, QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from src.app.main_window import DISCLAIMER_TEXT, MainWindow  # noqa: E402
from src.app.themes import THEME_AUTO, THEME_DARK, THEME_LIGHT  # noqa: E402
from src.db import UpdateResult, connect, get_app_icon_path, init_database  # noqa: E402
from src.pipeline.anvisa import ANVISA_CSV_URL, DownloadMetadata, import_anvisa_csv  # noqa: E402

FIXTURE_CSV = Path(__file__).resolve().parent / "fixtures" / "anvisa_sample.csv"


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
        etag='"etag-ui-test"',
        last_modified="Wed, 23 Dec 2026 10:01:39 GMT",
    )
    import_anvisa_csv(csv_path=FIXTURE_CSV, db_path=db_path, metadata=meta)
    return db_path


def test_main_window_opens_and_closes(tmp_path: Path) -> None:
    """Garante que a janela principal abre e fecha sem erro com banco isolado."""
    app = _get_app()
    db_path = _build_fixture_db(tmp_path)
    window = MainWindow(regulatorio_db_path=db_path)

    window.show()
    app.processEvents()
    assert window.isVisible()

    # Rodapé fixo sempre visível com aviso legal, data e botão Atualizar
    assert window.disclaimer_label.text() == DISCLAIMER_TEXT
    assert window.anvisa_date_label.text() == "Dados da ANVISA de 23/12/2026"
    assert window.update_button.text() == "Atualizar"

    closed = window.close()
    app.processEvents()
    assert closed is True
    assert not window.isVisible()


def test_search_limit_50_and_detail_panel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Valida limite máximo de 50 itens na busca e exibição completa da ficha."""
    app = _get_app()
    db_path = tmp_path / "regulatorio_60.db"
    init_database(db_path, "regulatorio")

    # Insere 65 produtos [FICTÍCIO] para testar o teto de 50 resultados
    with connect(db_path) as conn:
        fid = conn.execute(
            "INSERT INTO fonte (nome, url, data_documento, data_coleta) VALUES (?, ?, ?, ?)",
            ("[FICTÍCIO] ANVISA", "https://ficticio.example.invalid/anvisa", "2026-12-23", "2026-12-23"),
        ).lastrowid
        fab_id = conn.execute(
            "INSERT INTO fabricante (razao_social, cnpj, fonte_id) VALUES (?, ?, ?)",
            ("[FICTÍCIO] Lab Teste", "00000000000100", fid),
        ).lastrowid
        for i in range(65):
            pid = conn.execute(
                """
                INSERT INTO produto (
                    co_seq_produto, nome_comercial, nome_normalizado, categoria_regulatoria,
                    principio_ativo_texto, fabricante_id, codigo_atc, tarja, referencia_texto,
                    url_bulario, fonte_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    1000 + i,
                    f"[FICTÍCIO] MedTeste {i:02d}",
                    f"ficticio medteste {i:02d}",
                    "Similar",
                    "[FICTÍCIO] Substância X",
                    fab_id,
                    "N02BE01",
                    "2",
                    "[FICTÍCIO] RefX",
                    "https://consultas.anvisa.gov.br/#/bulario/q/",
                    fid,
                ),
            ).lastrowid
            conn.execute(
                """
                INSERT INTO registro (
                    produto_id, numero_registro, numero_processo, situacao, fonte_id
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (pid, f"1000000{i:02d}", f"253510000000000{i:02d}", "Ativo", fid),
            )
            conn.execute(
                """
                INSERT INTO relacao_produto (
                    produto_id, referencia_nome_origem, tipo, intercambialidade, fonte_id
                ) VALUES (?, ?, 'similar', 'nao_confirmada', ?)
                """,
                (pid, "[FICTÍCIO] RefX", fid),
            )

    window = MainWindow(regulatorio_db_path=db_path)
    app.processEvents()

    # Busca vazia ou ampla respeita teto de 50 itens
    count = window.perform_search("MedTeste")
    assert count == 50
    assert window.results_list.count() == 50

    # Busca filtrada encontra exatamente 1 item e preenche a ficha
    count_one = window.perform_search("MedTeste 07")
    assert count_one == 1
    app.processEvents()

    assert window.source_badge.text() == "Registro ANVISA"
    assert "MedTeste 07" in window.detail_title.text()
    body = window.detail_body.text()
    assert "Substância X" in body
    assert "100000007" in body
    assert "25351000000000007" in body
    assert "N02BE01" in body
    assert "nao_confirmada" in body

    # Botão "Abrir no Bulário ANVISA" copia registro e chama openUrl
    opened_urls: list[str] = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened_urls.append(url.toString()) or True)
    copied = window.open_current_in_bulario()
    assert copied == "100000007"
    assert opened_urls == ["https://consultas.anvisa.gov.br/#/bulario/q/"]

    window.close()


def test_theme_switching_and_navigation(tmp_path: Path) -> None:
    """Valida alternância de tema Claro/Escuro/Automático, abas e atalho Ctrl+K."""
    app = _get_app()
    db_path = _build_fixture_db(tmp_path)
    window = MainWindow(regulatorio_db_path=db_path, initial_theme=THEME_LIGHT)

    # Modo Claro
    assert window.apply_theme(THEME_LIGHT) == THEME_LIGHT
    qss_light = window.styleSheet()
    assert "#FFD9C0" in qss_light
    assert "#BD0000" in qss_light

    # Modo Escuro
    assert window.apply_theme(THEME_DARK) == THEME_DARK
    qss_dark = window.styleSheet()
    assert "#0E0B16" in qss_dark
    assert "#8E4A92" in qss_dark
    assert "#141B3A" in qss_dark
    assert "#E61F93" in qss_dark

    # Modo Automático resolve para claro ou escuro sem erro
    resolved = window.apply_theme(THEME_AUTO)
    assert resolved in (THEME_LIGHT, THEME_DARK)

    # Navegação para abas vazias e retorno via Ctrl+K (focus_search)
    window.switch_page("favoritos")
    assert window.pages.currentIndex() == window._page_indices["favoritos"]
    window.switch_page("colecoes")
    assert window.pages.currentIndex() == window._page_indices["colecoes"]
    window.focus_search()
    assert window.pages.currentIndex() == window._page_indices["busca"]

    # Rodapé continua visível em todas as abas
    assert window.disclaimer_label.text() == DISCLAIMER_TEXT

    window.close()
    app.processEvents()


def test_update_button_runs_async_without_blocking(tmp_path: Path) -> None:
    """Valida botão Atualizar conectado ao serviço da Etapa 5 em segundo plano."""
    app = _get_app()
    db_path = _build_fixture_db(tmp_path)

    def _fake_update(db_path: Path, cache_dir: Path) -> UpdateResult:
        return UpdateResult(
            status="up_to_date",
            message="Base regulatória já está atualizada (HTTP 304).",
            data_label="Dados da ANVISA de 23/12/2026",
        )

    window = MainWindow(regulatorio_db_path=db_path, update_fn=_fake_update)
    window.trigger_anvisa_update()
    assert window._update_worker is not None
    window._update_worker.wait(5000)
    app.processEvents()

    assert window.update_button.isEnabled()
    assert "atualizada" in window.update_status_label.text().lower()
    window.close()


def test_app_icon_exists_loads_and_applied_to_window(tmp_path: Path) -> None:
    """Valida que o ícone PNG/ICO existe, carrega como QIcon não nulo e é aplicado à janela."""
    app = _get_app()
    png_path = get_app_icon_path(platform_name="linux")
    ico_path = get_app_icon_path(platform_name="win32")
    assert png_path.exists()
    assert ico_path.exists()

    icon = QIcon(str(png_path))
    assert not icon.isNull()

    db_path = _build_fixture_db(tmp_path)
    window = MainWindow(regulatorio_db_path=db_path)
    assert not window.windowIcon().isNull()
    window.close()
    app.processEvents()
