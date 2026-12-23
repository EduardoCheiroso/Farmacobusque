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
    """Garante tela inicial limpa ao abrir (sem lista automática) e fechamento sem erro."""
    app = _get_app()
    db_path = _build_fixture_db(tmp_path)
    window = MainWindow(regulatorio_db_path=db_path)

    window.show()
    app.processEvents()
    assert window.isVisible()

    # Abre na tela inicial limpa (landing), sem carregar lista automaticamente
    assert window.search_stack.currentWidget() is window.landing_view
    assert window.results_list.count() == 0

    # Rodapé fixo sempre visível com aviso legal, data e botão Atualizar
    assert window.disclaimer_label.text() == DISCLAIMER_TEXT
    assert window.anvisa_date_label.text() == "Dados da ANVISA de 23/12/2026"
    assert window.update_button.text() == "Atualizar"

    # Pesquisar troca para a visão de resultados; clicar em 'Busca' reseta para a tela inicial
    window.perform_search("captopril")
    assert window.search_stack.currentWidget() is window.results_view
    window._on_busca_nav_clicked()
    assert window.search_stack.currentWidget() is window.landing_view
    assert window.results_list.count() == 0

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

    # Botão "Abrir no Bulário ANVISA" copia nome, exibe aviso e abre URL com nomeProduto
    opened_urls: list[str] = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened_urls.append(url.toString()) or True)
    copied = window.open_current_in_bulario()
    assert copied == "[FICTÍCIO] MedTeste 07"
    assert opened_urls and opened_urls[0].startswith("https://consultas.anvisa.gov.br/#/bulario/q/?nomeProduto=")
    assert "Ctrl+V" in window.update_status_label.text()

    window.close()


def test_theme_switching_and_navigation(tmp_path: Path) -> None:
    """Valida alternância de tema pelo botão cápsula (Claro/Escuro/Automático), abas e Ctrl+K."""
    app = _get_app()
    db_path = _build_fixture_db(tmp_path)
    window = MainWindow(regulatorio_db_path=db_path, initial_theme=THEME_LIGHT)

    # Modo Claro
    assert window.apply_theme(THEME_LIGHT) == THEME_LIGHT
    assert window.theme_button.text() == "Tema: Claro"
    qss_light = window.styleSheet()
    assert "#FFD9C0" in qss_light
    assert "#BD0000" in qss_light

    # Alternância pelo botão cápsula -> Escuro
    assert window.cycle_theme() == THEME_DARK
    assert window.theme_button.text() == "Tema: Escuro"
    qss_dark = window.styleSheet()
    assert "#0E0B16" in qss_dark
    assert "#8E4A92" in qss_dark
    assert "#141B3A" in qss_dark
    assert "#E61F93" in qss_dark

    # Próximo clique -> Automático
    resolved = window.cycle_theme()
    assert window.theme_button.text() == "Tema: Automático"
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


def test_grouped_search_no_duplicates_and_fabricantes_section(tmp_path: Path) -> None:
    """Valida agrupamento sem repetições na busca e seção Fabricantes + Via/Concentrações na ficha."""
    app = _get_app()
    db_path = tmp_path / "regulatorio_group.db"
    init_database(db_path, "regulatorio")

    with connect(db_path) as conn:
        fid = conn.execute(
            "INSERT INTO fonte (nome, url, data_documento, data_coleta) VALUES (?, ?, ?, ?)",
            ("[FICTÍCIO] ANVISA", "https://ficticio.example.invalid/anvisa", "2026-12-23", "2026-12-23"),
        ).lastrowid
        fab1 = conn.execute(
            "INSERT INTO fabricante (razao_social, cnpj, fonte_id) VALUES (?, ?, ?)",
            ("[FICTÍCIO] Lab Um S/A", "00000000000101", fid),
        ).lastrowid
        fab2 = conn.execute(
            "INSERT INTO fabricante (razao_social, cnpj, fonte_id) VALUES (?, ?, ?)",
            ("[FICTÍCIO] Lab Dois Ltda", "00000000000202", fid),
        ).lastrowid
        for idx, fab_id in enumerate((fab1, fab2), start=1):
            pid = conn.execute(
                """
                INSERT INTO produto (
                    co_seq_produto, nome_comercial, nome_normalizado, categoria_regulatoria,
                    principio_ativo_texto, fabricante_id, forma_fisica, fonte_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    3000 + idx,
                    "COMOV",
                    "comov",
                    "Similar",
                    "pregabalina",
                    fab_id,
                    "CAPSULA DURA",
                    fid,
                ),
            ).lastrowid
            conn.execute(
                "INSERT INTO registro (produto_id, numero_registro, situacao, fonte_id) VALUES (?, ?, 'Ativo', ?)",
                (pid, f"10497156{idx}", fid),
            )
            conn.execute(
                "INSERT INTO apresentacao (produto_id, descricao, concentracao, forma_fisica, fonte_id) "
                "VALUES (?, '75 MG CAP DURA CT 30', '75 mg, 150 mg', 'CAPSULA DURA', ?)",
                (pid, fid),
            )

    window = MainWindow(regulatorio_db_path=db_path)
    count = window.perform_search("COMOV")
    app.processEvents()
    # 2 registros do mesmo medicamento aparecem como 1 item único agrupado na lista
    assert count == 1
    assert window.results_list.count() == 1
    assert "2 fabricantes" in window.results_list.item(0).text()

    body = window.detail_body.text()
    assert "Fabricantes (2)" in body
    assert "Lab Um S/A" in body
    assert "Lab Dois Ltda" in body
    assert "CAPSULA DURA" in body
    assert "Via de administração:</b> Oral" in body
    assert "75 mg" in body
    assert "1. Para quê / Para quem é utilizado?" in body
    assert "2. Contraindicações (quando não usar)" in body
    assert "3. Interações medicamentosas (o que não misturar)" in body
    assert "4. Reações adversas / Efeitos adversos" in body
    assert "Ainda não extraído da bula" in body
    window.close()


def test_derive_administration_routes_deterministic() -> None:
    """Valida derivação determinística de Via de administração a partir da Forma farmacêutica."""
    from src.app.regulatorio_repo import derive_administration_routes

    assert derive_administration_routes(["COMPRIMIDO REVESTIDO"]) == ["Oral"]
    assert derive_administration_routes(["SPRAY NASAL"]) == ["Nasal"]
    assert derive_administration_routes(["COLÍRIO"]) == ["Oftálmica"]
    assert derive_administration_routes(["SOLUÇÃO OTOLÓGICA"]) == ["Otológica"]
    assert derive_administration_routes(["CREME DERMATOLÓGICO"]) == ["Tópica / Dermatológica"]
    assert derive_administration_routes(["SOLUÇÃO INJETÁVEL"]) == ["Injetável"]
    assert derive_administration_routes(["SUPOSITÓRIO"]) == ["Retal"]
    assert derive_administration_routes(["CREME VAGINAL"]) == ["Vaginal"]
    assert derive_administration_routes(["AEROSSOL"]) == ["Inalatória"]
    assert derive_administration_routes(["FORMA AMBIGUA"]) == []
