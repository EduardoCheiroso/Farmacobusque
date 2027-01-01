"""Janela principal leve e moderna do Farmacobusque em PySide6."""

from __future__ import annotations

import html as html_lib
import urllib.parse
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from src.app.conteudo_repo import (
    ConditionDetailView,
    get_articles_for_product,
    get_bula_sections,
    get_condition_detail,
    get_conditions_for_product,
    search_conditions,
)
from src.app.regulatorio_repo import (
    MAX_SEARCH_RESULTS,
    ROUTE_UNINFORMED_TEXT,
    ProductDetail,
    get_product_detail,
    search_products_response,
)
from src.app.themes import (
    THEME_AUTO,
    THEME_DARK,
    THEME_LIGHT,
    get_stylesheet,
    resolve_effective_theme,
)
from src.app.updater import AppUpdateResult, check_for_app_update
from src.app.version import APP_NAME, APP_VERSION, GITHUB_REPO_URL
from src.db import (
    USER_DB_FILENAMES,
    PackageValidationError,
    UpdateResult,
    add_collection_item,
    backup_user_databases,
    create_collection,
    delete_collection,
    delete_note,
    ensure_user_databases,
    ensure_user_regulatorio_db,
    export_collection_json,
    export_own_corrections_json,
    get_anvisa_data_label,
    get_app_icon_path,
    get_bundled_data_dir,
    get_user_nickname,
    has_active_corrections,
    import_collection_json,
    import_corrections_items,
    is_favorite,
    list_collection_items,
    list_collections,
    list_favorites,
    list_notes,
    parse_corrections_package_json,
    remove_collection_item,
    rename_collection,
    resolve_field_value,
    restore_original_field,
    restore_user_databases,
    save_note,
    save_own_correction,
    set_user_nickname,
    toggle_favorite,
    update_regulatorio_from_remote,
)
from src.pipeline.anvisa.download import BULARIO_BASE_URL

DISCLAIMER_TEXT = (
    "As informações são reunidas automaticamente de fontes públicas e podem conter erros, "
    "estar incompletas ou desatualizadas. Confira sempre o documento original pelo link. "
    "Este programa não substitui profissional de saúde."
)
LITERATURE_NOTICE = "A existência de estudo não significa indicação aprovada."
CONDITION_PRECISION_NOTICE = (
    "Aviso de precisão limitada: as associações por condição são extraídas automaticamente "
    "de trechos de bulas e títulos da literatura. Não classificam uso off-label nem substituem "
    "avaliação clínica. Confira sempre a fonte original."
)
BULA_PENDING_MESSAGE = (
    "Ainda não extraído da bula — consulte pelo botão Abrir no Bulário ANVISA."
)

EDITABLE_PRODUCT_FIELDS: tuple[tuple[str, str], ...] = (
    ("principio_ativo", "Princípio ativo"),
    ("categoria_regulatoria", "Categoria regulatória"),
    ("fabricante", "Fabricante"),
    ("tarja", "Tarja"),
    ("referencia_texto", "Referência indicada na fonte"),
)

_THEME_CYCLE: tuple[str, ...] = (THEME_LIGHT, THEME_DARK, THEME_AUTO)
_THEME_LABELS: dict[str, str] = {
    THEME_LIGHT: "Tema: Claro",
    THEME_DARK: "Tema: Escuro",
    THEME_AUTO: "Tema: Automático",
}


class _UpdateWorker(QThread):
    """Executa atualização de regulatorio.db em thread separada sem travar a interface."""

    finished_update = Signal(object)

    def __init__(
        self,
        db_path: Path,
        cache_dir: Path,
        update_fn: Callable[..., UpdateResult] = update_regulatorio_from_remote,
    ) -> None:
        super().__init__()
        self._db_path = db_path
        self._cache_dir = cache_dir
        self._update_fn = update_fn

    def run(self) -> None:
        result = self._update_fn(db_path=self._db_path, cache_dir=self._cache_dir)
        self.finished_update.emit(result)


class _AppUpdateWorker(QThread):
    """Verifica novas versões do aplicativo no GitHub Releases em thread separada."""

    finished_check = Signal(object)

    def __init__(
        self,
        check_fn: Callable[..., AppUpdateResult] = check_for_app_update,
        current_version: str = APP_VERSION,
    ) -> None:
        super().__init__()
        self._check_fn = check_fn
        self._current_version = current_version

    def run(self) -> None:
        result = self._check_fn(current_version=self._current_version)
        self.finished_check.emit(result)


class _AppUpdateDialog(QDialog):
    """Diálogo limpo exibindo nova versão disponível no GitHub Releases."""

    def __init__(self, result: AppUpdateResult, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._result = result
        self.setWindowTitle(f"Atualização disponível — {APP_NAME}")
        self.resize(540, 380)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        header = QLabel(
            f"<b>Nova versão do {html_lib.escape(APP_NAME)} disponível!</b><br>"
            f"Versão atual: <b>v{html_lib.escape(result.current_version)}</b> &nbsp;→&nbsp; "
            f"Nova versão: <b>v{html_lib.escape(result.latest_version or '')}</b>"
        )
        header.setWordWrap(True)
        layout.addWidget(header)

        notes_label = QLabel("<b>Resumo das novidades:</b>")
        layout.addWidget(notes_label)

        self.notes_view = QTextEdit()
        self.notes_view.setReadOnly(True)
        self.notes_view.setPlainText(
            result.release_notes or "Consulte as notas completas da versão na página do GitHub."
        )
        layout.addWidget(self.notes_view, stretch=1)

        preserve_notice = QLabel(
            "Seus dados pessoais (<b>biblioteca.db</b>, <b>notas.db</b> e <b>correcoes.db</b>) "
            "ficam em uma pasta separada e são preservados ao atualizar o programa."
        )
        preserve_notice.setWordWrap(True)
        layout.addWidget(preserve_notice)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)

        self.download_button = QPushButton("Baixar no GitHub")
        self.download_button.setProperty("accent", True)
        self.download_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.download_button.clicked.connect(self._open_release_url)
        btn_row.addWidget(self.download_button)

        self.close_button = QPushButton("Fechar")
        self.close_button.setProperty("pill", True)
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.clicked.connect(self.accept)
        btn_row.addWidget(self.close_button)
        layout.addLayout(btn_row)

    def _open_release_url(self) -> None:
        target = self._result.html_url or f"{GITHUB_REPO_URL}/releases"
        QDesktopServices.openUrl(QUrl(target))
        self.accept()


class _CorrectionsImportDialog(QDialog):
    """Diálogo de revisão para aceitar tudo, escolher uma a uma ou ignorar correções JSON."""

    def __init__(self, items: list[dict[str, object]], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Importar correções (.json)")
        self.resize(620, 420)
        self._checkboxes: list[QCheckBox] = []

        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(
                f"{len(items)} correção(ões) encontrada(s) no pacote. "
                "Marque as que deseja importar (suas correções próprias sempre têm prioridade):"
            )
        )

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        box_layout = QVBoxLayout(container)
        for item in items:
            desc = (
                f"[{item['tipo_registro']} #{item['registro_id']} · {item['campo']}] "
                f"por {item['autor_apelido']}: \"{item['valor_corrigido']}\""
            )
            cb = QCheckBox(desc)
            cb.setChecked(True)
            self._checkboxes.append(cb)
            box_layout.addWidget(cb)
        box_layout.addStretch(1)
        scroll.setWidget(container)
        layout.addWidget(scroll, stretch=1)

        btn_row = QHBoxLayout()
        btn_all = QPushButton("Marcar todas")
        btn_all.clicked.connect(lambda: [cb.setChecked(True) for cb in self._checkboxes])
        btn_none = QPushButton("Desmarcar todas")
        btn_none.clicked.connect(lambda: [cb.setChecked(False) for cb in self._checkboxes])
        btn_row.addWidget(btn_all)
        btn_row.addWidget(btn_none)
        btn_row.addStretch(1)
        layout.addLayout(btn_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected_indices(self) -> set[int]:
        return {idx for idx, cb in enumerate(self._checkboxes) if cb.isChecked()}


class MainWindow(QMainWindow):
    """Janela principal do Farmacobusque conectada aos 5 bancos SQLite."""

    def __init__(
        self,
        regulatorio_db_path: Path | None = None,
        conteudo_db_path: Path | None = None,
        user_data_dir: Path | None = None,
        initial_theme: str = THEME_AUTO,
        update_fn: Callable[..., UpdateResult] = update_regulatorio_from_remote,
        app_update_fn: Callable[..., AppUpdateResult] = check_for_app_update,
    ) -> None:
        super().__init__()
        self.setWindowTitle("Farmacobusque — Enciclopédia de Medicamentos")
        self.resize(1160, 760)
        self._icon_path = get_app_icon_path()
        if self._icon_path.exists():
            self.setWindowIcon(QIcon(str(self._icon_path)))

        self._update_fn = update_fn
        self._update_worker: _UpdateWorker | None = None
        self._app_update_fn = app_update_fn
        self._app_update_worker: _AppUpdateWorker | None = None
        self._app_update_dialog: _AppUpdateDialog | None = None
        self._current_detail: ProductDetail | None = None
        self._theme_mode = initial_theme
        self.conteudo_db_path = (
            Path(conteudo_db_path)
            if conteudo_db_path is not None
            else get_bundled_data_dir() / "conteudo.db"
        )

        if regulatorio_db_path is not None:
            self.regulatorio_db_path = Path(regulatorio_db_path)
            effective_user_dir = (
                Path(user_data_dir)
                if user_data_dir is not None
                else self.regulatorio_db_path.parent
            )
            user_paths = ensure_user_databases(override_dir=effective_user_dir)
        else:
            user_paths = ensure_user_databases(override_dir=user_data_dir)
            self.regulatorio_db_path, _, _ = ensure_user_regulatorio_db(user_data_dir=user_data_dir)
            effective_user_dir = self.regulatorio_db_path.parent

        self.user_data_dir = effective_user_dir
        self.biblioteca_db_path = user_paths["biblioteca"]
        self.notas_db_path = user_paths["notas"]
        self.correcoes_db_path = user_paths["correcoes"]
        self._cache_dir = self.user_data_dir / "cache"

        self._nav_buttons: dict[str, QPushButton] = {}
        self._build_ui()
        self._setup_shortcuts()
        self.apply_theme(self._theme_mode)
        self.refresh_anvisa_date()
        self.refresh_favorites_view()
        self.refresh_collections_view()
        # Abre sempre na tela inicial limpa focada na busca (sem carregar lista automaticamente)
        self.reset_to_landing()

    def _build_ui(self) -> None:
        central = QWidget(self)
        central.setObjectName("CentralRoot")
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._build_top_bar())

        self.pages = QStackedWidget()
        self._page_indices: dict[str, int] = {}
        self._page_indices["busca"] = self.pages.addWidget(self._build_search_page())
        self._page_indices["favoritos"] = self.pages.addWidget(self._build_favorites_page())
        self._page_indices["colecoes"] = self.pages.addWidget(self._build_collections_page())
        self._page_indices["ajuda"] = self.pages.addWidget(
            self._build_placeholder_page(
                "Ajuda",
                f"Versão instalada: {APP_NAME} v{APP_VERSION}\n\n"
                "• Use Ctrl+K a qualquer momento para focar a barra de busca.\n"
                "• Pesquise por nome comercial, princípio ativo, registro ANVISA ou condição clínica.\n"
                "• Clique em 'Busca' no menu superior para voltar à tela inicial limpa.\n"
                "• Use 'Abrir no Bulário ANVISA' na ficha para abrir a consulta e copiar o nome automaticamente.\n"
                "• Suas notas, favoritos, coleções e correções ficam salvas localmente na pasta de dados do usuário.\n"
                "• Para verificar novas versões do programa, acesse Configurações → Verificar atualizações do aplicativo.\n"
                "• Este programa não mostra posologia e não substitui profissional de saúde.",
            )
        )
        self._page_indices["configuracoes"] = self.pages.addWidget(self._build_settings_page())
        root_layout.addWidget(self.pages, stretch=1)

        root_layout.addWidget(self._build_footer_bar())

        self.setCentralWidget(central)
        self.switch_page("busca")

    def _build_top_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(10)

        title = QLabel("Farmacobusque")
        title.setObjectName("AppTitle")
        layout.addWidget(title)

        nav_specs = [
            ("busca", "Busca"),
            ("favoritos", "Favoritos"),
            ("colecoes", "Coleções"),
            ("ajuda", "Ajuda"),
            ("configuracoes", "Configurações"),
        ]
        for key, label in nav_specs:
            btn = QPushButton(label)
            btn.setProperty("nav", True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if key == "busca":
                btn.clicked.connect(self._on_busca_nav_clicked)
            else:
                btn.clicked.connect(lambda _checked=False, k=key: self.switch_page(k))
            self._nav_buttons[key] = btn
            layout.addWidget(btn)

        layout.addStretch(1)

        # Botão/cápsula limpo de alternância de tema (sem QComboBox)
        self.theme_button = QPushButton(_THEME_LABELS.get(self._theme_mode, "Tema: Automático"))
        self.theme_button.setObjectName("ThemeToggleButton")
        self.theme_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_button.clicked.connect(self.cycle_theme)
        layout.addWidget(self.theme_button)

        return bar

    def _build_search_page(self) -> QWidget:
        """Página de Busca com dois estados: tela inicial limpa (landing) e resultados + ficha."""
        container = QWidget()
        outer = QVBoxLayout(container)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.search_stack = QStackedWidget()
        self.landing_view = self._build_landing_view()
        self.results_view = self._build_results_view()
        self.search_stack.addWidget(self.landing_view)
        self.search_stack.addWidget(self.results_view)

        outer.addWidget(self.search_stack, stretch=1)
        return container

    def _build_landing_view(self) -> QWidget:
        """Tela inicial limpa e centralizada focada na barra de busca."""
        view = QWidget()
        view.setObjectName("LandingView")
        layout = QVBoxLayout(view)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(16)

        layout.addStretch(2)

        # Ícone + Identidade
        if self._icon_path.exists():
            icon_lbl = QLabel()
            pix = QPixmap(str(self._icon_path)).scaled(
                76,
                76,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            icon_lbl.setPixmap(pix)
            icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(icon_lbl)

        hero_title = QLabel("Farmacobusque")
        hero_title.setObjectName("HeroTitle")
        hero_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hero_title)

        hero_sub = QLabel("Enciclopédia de medicamentos registrados no Brasil")
        hero_sub.setObjectName("HeroSubtitle")
        hero_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hero_sub)

        layout.addSpacing(10)

        # Barra de busca centralizada em cápsula
        search_bar_holder = QHBoxLayout()
        search_bar_holder.addStretch(1)

        inner_row = QHBoxLayout()
        inner_row.setSpacing(10)

        self.hero_search_input = QLineEdit()
        self.hero_search_input.setObjectName("HeroSearchInput")
        self.hero_search_input.setPlaceholderText("Pesquise o que quiser")
        self.hero_search_input.setMinimumWidth(460)
        self.hero_search_input.setMaximumWidth(640)
        self.hero_search_input.returnPressed.connect(
            lambda: self.perform_search(self.hero_search_input.text())
        )
        inner_row.addWidget(self.hero_search_input)

        self.hero_search_button = QPushButton("Buscar")
        self.hero_search_button.setObjectName("HeroSearchButton")
        self.hero_search_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hero_search_button.clicked.connect(
            lambda: self.perform_search(self.hero_search_input.text())
        )
        inner_row.addWidget(self.hero_search_button)

        search_bar_holder.addLayout(inner_row)
        search_bar_holder.addStretch(1)
        layout.addLayout(search_bar_holder)

        hero_hint = QLabel(
            "Princípio ativo, nome comercial, registro ANVISA ou condição clínica  ·  Atalho Ctrl+K"
        )
        hero_hint.setObjectName("HeroHint")
        hero_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hero_hint)

        layout.addStretch(3)
        return view

    def _build_results_view(self) -> QWidget:
        """Visão de resultados + painel da ficha (exibida somente após pesquisar)."""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(18, 14, 18, 12)
        layout.setSpacing(10)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchInput")
        self.search_input.setPlaceholderText("Pesquise o que quiser (Ctrl+K)")
        self.search_input.returnPressed.connect(lambda: self.perform_search(self.search_input.text()))
        search_row.addWidget(self.search_input, stretch=1)

        self.search_button = QPushButton("Buscar")
        self.search_button.setProperty("accent", True)
        self.search_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.search_button.clicked.connect(lambda: self.perform_search(self.search_input.text()))
        search_row.addWidget(self.search_button)

        layout.addLayout(search_row)

        self.result_counter = QLabel("")
        self.result_counter.setObjectName("ResultCounter")
        layout.addWidget(self.result_counter)

        self.search_notice_label = QLabel("")
        self.search_notice_label.setObjectName("SearchNotice")
        self.search_notice_label.setWordWrap(True)
        self.search_notice_label.setVisible(False)
        layout.addWidget(self.search_notice_label)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        self.results_list = QListWidget()
        self.results_list.setObjectName("ResultsList")
        self.results_list.setCursor(Qt.CursorShape.ArrowCursor)
        self.results_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.results_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results_list.currentItemChanged.connect(self._on_result_selected)
        splitter.addWidget(self.results_list)

        self.detail_scroll = QScrollArea()
        self.detail_scroll.setObjectName("DetailScroll")
        self.detail_scroll.setWidgetResizable(True)
        self.detail_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.detail_scroll.setCursor(Qt.CursorShape.ArrowCursor)

        self.detail_card = QFrame()
        self.detail_card.setObjectName("DetailCard")
        detail_layout = QVBoxLayout(self.detail_card)
        detail_layout.setSpacing(12)
        detail_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        badge_row = QHBoxLayout()
        badge_row.setSpacing(8)
        self.source_badge = QLabel("Registro ANVISA")
        self.source_badge.setObjectName("SourceBadge")
        badge_row.addWidget(self.source_badge)

        self.bula_badge = QLabel("Extraído automaticamente da bula")
        self.bula_badge.setObjectName("BulaBadge")
        self.bula_badge.setVisible(False)
        badge_row.addWidget(self.bula_badge)

        self.literature_badge = QLabel("Estudado na literatura")
        self.literature_badge.setObjectName("LitBadge")
        self.literature_badge.setVisible(False)
        badge_row.addWidget(self.literature_badge)
        badge_row.addStretch(1)

        self.bulario_button = QPushButton("Abrir no Bulário ANVISA")
        self.bulario_button.setProperty("accent", True)
        self.bulario_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bulario_button.setEnabled(False)
        self.bulario_button.clicked.connect(self.open_current_in_bulario)
        badge_row.addWidget(self.bulario_button)
        detail_layout.addLayout(badge_row)

        user_actions = QHBoxLayout()
        user_actions.setSpacing(8)
        self.favorite_button = QPushButton("Favoritar")
        self.favorite_button.setProperty("pill", True)
        self.favorite_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.favorite_button.setEnabled(False)
        self.favorite_button.clicked.connect(self.toggle_current_favorite)
        user_actions.addWidget(self.favorite_button)

        self.add_to_collection_button = QPushButton("Adicionar à coleção")
        self.add_to_collection_button.setProperty("pill", True)
        self.add_to_collection_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_to_collection_button.setEnabled(False)
        self.add_to_collection_button.clicked.connect(self.prompt_add_current_to_collection)
        user_actions.addWidget(self.add_to_collection_button)

        self.edit_field_button = QPushButton("Corrigir campo")
        self.edit_field_button.setProperty("pill", True)
        self.edit_field_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.edit_field_button.setEnabled(False)
        self.edit_field_button.clicked.connect(self.prompt_edit_current_field)
        user_actions.addWidget(self.edit_field_button)

        self.restore_original_button = QPushButton("Restaurar original")
        self.restore_original_button.setProperty("pill", True)
        self.restore_original_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.restore_original_button.setEnabled(False)
        self.restore_original_button.clicked.connect(self.restore_current_original)
        user_actions.addWidget(self.restore_original_button)
        user_actions.addStretch(1)
        detail_layout.addLayout(user_actions)

        self.detail_title = QLabel("")
        self.detail_title.setObjectName("DetailTitle")
        self.detail_title.setWordWrap(True)
        detail_layout.addWidget(self.detail_title)

        self.detail_body = QLabel("")
        self.detail_body.setObjectName("DetailBody")
        self.detail_body.setWordWrap(True)
        self.detail_body.setTextFormat(Qt.TextFormat.RichText)
        self.detail_body.setOpenExternalLinks(True)
        self.detail_body.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        detail_layout.addWidget(self.detail_body)

        self.notes_section = QFrame()
        notes_layout = QVBoxLayout(self.notes_section)
        notes_layout.setContentsMargins(0, 10, 0, 0)
        notes_layout.setSpacing(6)
        notes_layout.addWidget(QLabel("<b>Notas pessoais (salvas apenas neste computador):</b>"))

        self.notes_list = QListWidget()
        self.notes_list.setObjectName("ResultsList")
        self.notes_list.setMaximumHeight(110)
        notes_layout.addWidget(self.notes_list)

        self.note_input = QTextEdit()
        self.note_input.setPlaceholderText("Escreva uma nota pessoal para este medicamento...")
        self.note_input.setMaximumHeight(72)
        notes_layout.addWidget(self.note_input)

        note_btns = QHBoxLayout()
        self.save_note_button = QPushButton("Salvar nota")
        self.save_note_button.setProperty("accent", True)
        self.save_note_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_note_button.clicked.connect(self.save_current_note)
        note_btns.addWidget(self.save_note_button)

        self.delete_note_button = QPushButton("Excluir nota selecionada")
        self.delete_note_button.setProperty("pill", True)
        self.delete_note_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_note_button.clicked.connect(self.delete_selected_note)
        note_btns.addWidget(self.delete_note_button)
        note_btns.addStretch(1)
        notes_layout.addLayout(note_btns)

        self.notes_section.setVisible(False)
        detail_layout.addWidget(self.notes_section)

        self.detail_scroll.setWidget(self.detail_card)
        splitter.addWidget(self.detail_scroll)
        splitter.setSizes([360, 760])

        layout.addWidget(splitter, stretch=1)
        return page

    def _build_favorites_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 20)
        card = QFrame()
        card.setObjectName("InfoCard")
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(10)

        lbl = QLabel("Favoritos")
        lbl.setObjectName("DetailTitle")
        card_layout.addWidget(lbl)

        self.favorites_list = QListWidget()
        self.favorites_list.setObjectName("ResultsList")
        self.favorites_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        card_layout.addWidget(self.favorites_list, stretch=1)

        btn_row = QHBoxLayout()
        btn_open = QPushButton("Abrir ficha")
        btn_open.setProperty("accent", True)
        btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_open.clicked.connect(self._open_selected_favorite)
        btn_row.addWidget(btn_open)

        btn_rem = QPushButton("Remover favorito")
        btn_rem.setProperty("pill", True)
        btn_rem.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_rem.clicked.connect(self._remove_selected_favorite)
        btn_row.addWidget(btn_rem)
        btn_row.addStretch(1)
        card_layout.addLayout(btn_row)

        layout.addWidget(card)
        return page

    def _build_collections_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 20)
        card = QFrame()
        card.setObjectName("InfoCard")
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(10)

        lbl = QLabel("Coleções")
        lbl.setObjectName("DetailTitle")
        card_layout.addWidget(lbl)

        top_btns = QHBoxLayout()
        for text, handler in (
            ("Nova coleção", self._prompt_create_collection),
            ("Renomear", self._prompt_rename_collection),
            ("Excluir", self._delete_selected_collection),
            ("Exportar coleção (.json)", self._export_selected_collection_dialog),
            ("Importar coleção (.json)", self._import_collection_dialog),
        ):
            btn = QPushButton(text)
            btn.setProperty("pill", True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(handler)
            top_btns.addWidget(btn)
        top_btns.addStretch(1)
        card_layout.addLayout(top_btns)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        self.collections_list = QListWidget()
        self.collections_list.setObjectName("ResultsList")
        self.collections_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.collections_list.currentItemChanged.connect(self._on_collection_selected)
        split.addWidget(self.collections_list)

        right_box = QWidget()
        right_layout = QVBoxLayout(right_box)
        self.collection_items_list = QListWidget()
        self.collection_items_list.setObjectName("ResultsList")
        self.collection_items_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        right_layout.addWidget(self.collection_items_list, stretch=1)

        item_btns = QHBoxLayout()
        btn_open_item = QPushButton("Abrir item")
        btn_open_item.setProperty("accent", True)
        btn_open_item.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_open_item.clicked.connect(self._open_selected_collection_item)
        item_btns.addWidget(btn_open_item)

        btn_rem_item = QPushButton("Remover da coleção")
        btn_rem_item.setProperty("pill", True)
        btn_rem_item.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_rem_item.clicked.connect(self._remove_selected_collection_item)
        item_btns.addWidget(btn_rem_item)
        item_btns.addStretch(1)
        right_layout.addLayout(item_btns)

        split.addWidget(right_box)
        split.setSizes([320, 620])
        card_layout.addWidget(split, stretch=1)

        layout.addWidget(card)
        return page

    def _build_placeholder_page(self, title: str, message: str) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)
        card = QFrame()
        card.setObjectName("InfoCard")
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(12)

        lbl_title = QLabel(title)
        lbl_title.setObjectName("DetailTitle")
        card_layout.addWidget(lbl_title)

        lbl_msg = QLabel(message)
        lbl_msg.setWordWrap(True)
        card_layout.addWidget(lbl_msg)
        card_layout.addStretch(1)

        layout.addWidget(card)
        layout.addStretch(1)
        return page

    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)
        card = QFrame()
        card.setObjectName("InfoCard")
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(14)

        lbl_title = QLabel("Sistema / Configurações")
        lbl_title.setObjectName("DetailTitle")
        card_layout.addWidget(lbl_title)

        nick_row = QHBoxLayout()
        nick_row.addWidget(QLabel("Apelido opcional (assinatura de correções):"))
        self.nickname_input = QLineEdit()
        self.nickname_input.setText(get_user_nickname(self.biblioteca_db_path))
        nick_row.addWidget(self.nickname_input, stretch=1)
        self.save_nickname_button = QPushButton("Salvar apelido")
        self.save_nickname_button.setProperty("accent", True)
        self.save_nickname_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_nickname_button.clicked.connect(self.save_nickname_from_ui)
        nick_row.addWidget(self.save_nickname_button)
        card_layout.addLayout(nick_row)

        card_layout.addWidget(QLabel("<b>Compartilhamento seguro (.json):</b>"))
        share_row = QHBoxLayout()
        self.export_corrections_button = QPushButton("Exportar correções (.json)")
        self.export_corrections_button.setProperty("pill", True)
        self.export_corrections_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_corrections_button.clicked.connect(self._export_corrections_dialog)
        share_row.addWidget(self.export_corrections_button)

        self.import_corrections_button = QPushButton("Importar correções (.json)")
        self.import_corrections_button.setProperty("pill", True)
        self.import_corrections_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.import_corrections_button.clicked.connect(self._import_corrections_dialog)
        share_row.addWidget(self.import_corrections_button)
        share_row.addStretch(1)
        card_layout.addLayout(share_row)

        card_layout.addWidget(QLabel("<b>Backup e dados pessoais (biblioteca.db, notas.db, correcoes.db):</b>"))
        backup_row = QHBoxLayout()
        self.backup_button = QPushButton("Fazer backup")
        self.backup_button.setProperty("accent", True)
        self.backup_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.backup_button.clicked.connect(self._backup_user_data_dialog)
        backup_row.addWidget(self.backup_button)

        self.restore_backup_button = QPushButton("Restaurar backup")
        self.restore_backup_button.setProperty("pill", True)
        self.restore_backup_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.restore_backup_button.clicked.connect(self._restore_user_data_dialog)
        backup_row.addWidget(self.restore_backup_button)

        self.open_data_dir_button = QPushButton("Abrir pasta de dados")
        self.open_data_dir_button.setProperty("pill", True)
        self.open_data_dir_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_data_dir_button.clicked.connect(self.open_user_data_dir)
        backup_row.addWidget(self.open_data_dir_button)
        backup_row.addStretch(1)
        card_layout.addLayout(backup_row)

        self.settings_status_label = QLabel("")
        self.settings_status_label.setWordWrap(True)
        card_layout.addWidget(self.settings_status_label)

        card_layout.addWidget(
            QLabel(f"<b>Atualizações do aplicativo (versão atual: v{APP_VERSION}):</b>")
        )
        app_update_hint = QLabel(
            "Verifica manualmente no GitHub se há uma nova versão do programa. "
            "Este botão é independente do botão 'Atualizar' do rodapé, que atualiza apenas a base de medicamentos da ANVISA."
        )
        app_update_hint.setWordWrap(True)
        card_layout.addWidget(app_update_hint)

        app_update_row = QHBoxLayout()
        self.check_app_update_button = QPushButton("Verificar atualizações do aplicativo")
        self.check_app_update_button.setProperty("pill", True)
        self.check_app_update_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.check_app_update_button.clicked.connect(self.trigger_app_update_check)
        app_update_row.addWidget(self.check_app_update_button)

        self.app_version_label = QLabel(f"Versão instalada: v{APP_VERSION}")
        app_update_row.addWidget(self.app_version_label)
        app_update_row.addStretch(1)
        card_layout.addLayout(app_update_row)

        self.app_update_status_label = QLabel("")
        self.app_update_status_label.setWordWrap(True)
        card_layout.addWidget(self.app_update_status_label)
        card_layout.addStretch(1)

        layout.addWidget(card)
        layout.addStretch(1)
        return page

    def _build_footer_bar(self) -> QFrame:
        footer = QFrame()
        footer.setObjectName("FooterBar")
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(12)

        self.disclaimer_label = QLabel(DISCLAIMER_TEXT)
        self.disclaimer_label.setObjectName("DisclaimerLabel")
        self.disclaimer_label.setWordWrap(True)
        layout.addWidget(self.disclaimer_label, stretch=3)

        right_col = QVBoxLayout()
        right_col.setSpacing(2)
        self.anvisa_date_label = QLabel("")
        self.anvisa_date_label.setObjectName("AnvisaDateLabel")
        self.anvisa_date_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        right_col.addWidget(self.anvisa_date_label)

        self.update_status_label = QLabel("")
        self.update_status_label.setObjectName("UpdateStatusLabel")
        self.update_status_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        right_col.addWidget(self.update_status_label)
        layout.addLayout(right_col, stretch=1)

        self.update_button = QPushButton("Atualizar")
        self.update_button.setObjectName("UpdateButton")
        self.update_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_button.clicked.connect(self.trigger_anvisa_update)
        layout.addWidget(self.update_button)

        return footer

    def _setup_shortcuts(self) -> None:
        self.search_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self.search_shortcut.activated.connect(self.focus_search)

    def reset_to_landing(self) -> None:
        """Limpa a busca atual e volta para a tela inicial limpa focada na barra de pesquisa."""
        self.switch_page("busca")
        self.hero_search_input.clear()
        self.search_input.clear()
        self.results_list.clear()
        self._current_detail = None
        self._set_product_actions_enabled(False)
        self.bula_badge.setVisible(False)
        self.literature_badge.setVisible(False)
        self.notes_section.setVisible(False)
        self.search_notice_label.setVisible(False)
        self.search_stack.setCurrentWidget(self.landing_view)
        self.hero_search_input.setFocus()

    def _on_busca_nav_clicked(self) -> None:
        """Ao clicar em 'Busca', volta para a tela inicial limpa resetando a pesquisa."""
        self.reset_to_landing()

    def focus_search(self) -> None:
        """Atalho Ctrl+K: vai para a aba Busca e foca o campo de pesquisa ativo."""
        self.switch_page("busca")
        target = (
            self.hero_search_input
            if self.search_stack.currentWidget() is self.landing_view
            else self.search_input
        )
        target.setFocus()
        target.selectAll()

    def switch_page(self, key: str) -> None:
        """Alterna a página ativa e destaca o botão de navegação correspondente."""
        if key not in self._page_indices:
            return
        self.pages.setCurrentIndex(self._page_indices[key])
        for nav_key, btn in self._nav_buttons.items():
            btn.setProperty("active", nav_key == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if key == "favoritos":
            self.refresh_favorites_view()
        elif key == "colecoes":
            self.refresh_collections_view()

    def cycle_theme(self) -> str:
        """Alterna o tema entre Claro, Escuro e Automático pelo botão cápsula."""
        try:
            idx = _THEME_CYCLE.index(self._theme_mode)
            next_mode = _THEME_CYCLE[(idx + 1) % len(_THEME_CYCLE)]
        except ValueError:
            next_mode = THEME_LIGHT
        return self.apply_theme(next_mode)

    def apply_theme(self, mode: str) -> str:
        """Aplica tema centralizado (Claro, Escuro ou Automático) e retorna o tema efetivo."""
        self._theme_mode = mode
        self.theme_button.setText(_THEME_LABELS.get(mode, "Tema: Automático"))

        app = QApplication.instance()
        qss = get_stylesheet(mode, app=app if isinstance(app, QApplication) else None)
        self.setStyleSheet(qss)
        return resolve_effective_theme(mode, app=app if isinstance(app, QApplication) else None)

    def refresh_anvisa_date(self) -> None:
        """Atualiza o rótulo de data no rodapé."""
        self.anvisa_date_label.setText(get_anvisa_data_label(self.regulatorio_db_path))

    # ------------------------------------------------------------------
    # Busca e exibição de fichas (medicamento / condição)
    # ------------------------------------------------------------------

    def perform_search(self, query: str) -> int:
        """Executa busca FTS5 agrupada + condições sob demanda (máx. 50 itens)."""
        clean_q = (query or "").strip()
        if not clean_q:
            self.reset_to_landing()
            return 0

        self.switch_page("busca")
        self.search_stack.setCurrentWidget(self.results_view)
        self.search_input.setText(clean_q)
        self.hero_search_input.setText(clean_q)

        cond_items = search_conditions(self.conteudo_db_path, clean_q, limit=10)
        remaining = max(1, MAX_SEARCH_RESULTS - len(cond_items))
        response = search_products_response(
            self.regulatorio_db_path, clean_q, limit=remaining
        )
        items = response.items
        self.results_list.clear()

        for cond in cond_items:
            row_item = QListWidgetItem(f"[Condição] {cond.nome}")
            row_item.setData(Qt.ItemDataRole.UserRole, ("condicao", cond.condicao_id))
            self.results_list.addItem(row_item)

        for item in items:
            fab_suffix = (
                f" · {item.fabricantes_count} fabricantes" if item.fabricantes_count > 1 else ""
            )
            label = (
                f"{item.nome_comercial} — {item.principio_ativo} "
                f"({item.categoria_regulatoria}{fab_suffix})"
            )
            row_item = QListWidgetItem(label)
            row_item.setData(Qt.ItemDataRole.UserRole, ("produto", item.produto_id))
            self.results_list.addItem(row_item)

        total_shown = len(cond_items) + len(items)
        if total_shown == MAX_SEARCH_RESULTS:
            self.result_counter.setText(
                f"Exibindo {total_shown} resultados únicos (limite de {MAX_SEARCH_RESULTS}; refine a busca)."
            )
        else:
            self.result_counter.setText(f"{total_shown} resultado(s) encontrado(s).")

        notices: list[str] = []
        if response.used_fuzzy and response.corrected_suggestion:
            notices.append(
                f"Busca aproximada para '{clean_q}' (ex.: {response.corrected_suggestion})."
            )
        if response.ambiguous and response.ambiguity_notice:
            notices.append(response.ambiguity_notice)

        if notices:
            self.search_notice_label.setText(" ".join(notices))
            self.search_notice_label.setVisible(True)
        else:
            self.search_notice_label.setText("")
            self.search_notice_label.setVisible(False)

        if total_shown > 0:
            self.results_list.setCurrentRow(0)
        else:
            self._current_detail = None
            self._set_product_actions_enabled(False)
            self.bula_badge.setVisible(False)
            self.literature_badge.setVisible(False)
            self.notes_section.setVisible(False)
            self.detail_title.setText("Nenhum resultado encontrado.")
            self.detail_body.setText(
                "<p>Tente buscar pelo princípio ativo, nome comercial ou número de registro ANVISA.</p>"
            )

        return total_shown

    def _set_product_actions_enabled(self, enabled: bool) -> None:
        self.bulario_button.setEnabled(enabled)
        self.favorite_button.setEnabled(enabled)
        self.add_to_collection_button.setEnabled(enabled)
        self.edit_field_button.setEnabled(enabled)
        if not enabled:
            self.restore_original_button.setEnabled(False)

    def _on_result_selected(
        self, current: QListWidgetItem | None, _previous: QListWidgetItem | None
    ) -> None:
        if current is None:
            return
        payload = current.data(Qt.ItemDataRole.UserRole)
        if isinstance(payload, tuple) and len(payload) == 2:
            kind, item_id = payload
            if kind == "condicao":
                self.show_condition_detail(int(item_id))
            elif kind == "produto":
                self.show_product_detail(int(item_id))
        elif isinstance(payload, int):
            self.show_product_detail(payload)

    def _format_resolved_field(self, produto_id: int, campo: str, original_value: str) -> str:
        res = resolve_field_value(
            self.correcoes_db_path, "produto", produto_id, campo, original_value
        )
        rendered = html_lib.escape(res.value)
        if res.is_edited and res.badge_text:
            rendered += f" <i>[{html_lib.escape(res.badge_text)}]</i>"
        if res.source_changed and res.source_changed_notice:
            rendered += f" <b>({html_lib.escape(res.source_changed_notice)})</b>"
        return rendered

    def show_condition_detail(self, condicao_id: int) -> ConditionDetailView | None:
        """Exibe os princípios ativos associados à condição separados em bula vs. literatura."""
        self._current_detail = None
        self._set_product_actions_enabled(False)
        self.notes_section.setVisible(False)
        detail = get_condition_detail(
            self.conteudo_db_path, self.regulatorio_db_path, condicao_id
        )
        if detail is None:
            self.source_badge.setText("Condição clínica")
            self.bula_badge.setVisible(False)
            self.literature_badge.setVisible(False)
            self.detail_title.setText("Condição não encontrada.")
            self.detail_body.setText("")
            return None

        self.source_badge.setText("Pesquisa por condição")
        self.bula_badge.setText("Indicação em bula")
        self.bula_badge.setVisible(bool(detail.indicacoes_bula))
        self.literature_badge.setText("Estudado na literatura")
        self.literature_badge.setVisible(bool(detail.estudados_literatura))
        self.detail_title.setText(detail.nome)

        if detail.indicacoes_bula:
            bula_items = "".join(
                f"<li><b>{html_lib.escape(a.nome_principio_ou_produto)}</b> "
                f"(<i>Indicação em bula</i>)<br>"
                f"<small>{html_lib.escape(a.trecho_referencia)}<br>"
                f"Fonte ({html_lib.escape(a.data_fonte)}): "
                f"<a href='{html_lib.escape(a.url_fonte)}'>{html_lib.escape(a.url_fonte)}</a></small></li>"
                for a in detail.indicacoes_bula
            )
            bula_section = f"<ul>{bula_items}</ul>"
        else:
            bula_section = "<p>Nenhuma indicação em bula registrada para esta condição.</p>"

        if detail.estudados_literatura:
            lit_items = "".join(
                f"<li><b>{html_lib.escape(a.nome_principio_ou_produto)}</b> "
                f"(<i>Estudado na literatura</i>)<br>"
                f"<small>{html_lib.escape(a.trecho_referencia)}<br>"
                f"Fonte ({html_lib.escape(a.data_fonte)}): "
                f"<a href='{html_lib.escape(a.url_fonte)}'>{html_lib.escape(a.url_fonte)}</a></small></li>"
                for a in detail.estudados_literatura
            )
            lit_section = f"<ul>{lit_items}</ul>"
        else:
            lit_section = "<p>Nenhum artigo da literatura vinculado a esta condição.</p>"

        html = (
            f"<p><b>{html_lib.escape(CONDITION_PRECISION_NOTICE)}</b></p>"
            f"<hr>"
            f"<h3>Indicação em bula</h3>"
            f"{bula_section}"
            f"<hr>"
            f"<h3>Estudado na literatura</h3>"
            f"<p><i>{html_lib.escape(LITERATURE_NOTICE)}</i></p>"
            f"{lit_section}"
        )
        self.detail_body.setText(html)
        return detail

    def show_product_detail(self, produto_id: int) -> ProductDetail | None:
        """Carrega e exibe a ficha limpa e enriquecida do medicamento."""
        self.search_stack.setCurrentWidget(self.results_view)
        self.source_badge.setText("Registro ANVISA")
        self.bula_badge.setText("Extraído automaticamente da bula")
        self.literature_badge.setText("Estudado na literatura")
        detail = get_product_detail(self.regulatorio_db_path, produto_id)
        self._current_detail = detail
        if detail is None:
            self._set_product_actions_enabled(False)
            self.notes_section.setVisible(False)
            self.detail_title.setText("Ficha não encontrada.")
            self.detail_body.setText("")
            return None

        self._set_product_actions_enabled(True)
        fav = is_favorite(self.biblioteca_db_path, "produto", detail.produto_id)
        self.favorite_button.setText("Desfavoritar" if fav else "Favoritar")
        self.restore_original_button.setEnabled(
            has_active_corrections(self.correcoes_db_path, "produto", detail.produto_id)
        )

        self.detail_title.setText(detail.nome_comercial)

        # Forma farmacêutica e Via de administração (campos distintos, sem posologia!)
        forma_html = (
            html_lib.escape(", ".join(detail.formas_farmaceuticas))
            if detail.formas_farmaceuticas
            else "não informada na base"
        )
        via_html = (
            html_lib.escape(", ".join(detail.vias_administracao))
            if detail.vias_administracao
            else html_lib.escape(ROUTE_UNINFORMED_TEXT)
        )
        conc_html = (
            html_lib.escape(", ".join(detail.concentracoes))
            if detail.concentracoes
            else "não informado nos dados abertos"
        )

        # Fabricantes agrupados em seção dedicada
        if detail.fabricantes:
            fab_items = "".join(
                f"<li><b>{html_lib.escape(f.razao_social)}</b> "
                f"(CNPJ: {html_lib.escape(f.cnpj)} · Reg. {html_lib.escape(f.numero_registro)} · "
                f"{html_lib.escape(f.situacao)})</li>"
                for f in detail.fabricantes
            )
            fabricantes_html = f"<h3>Fabricantes ({len(detail.fabricantes)})</h3><ul>{fab_items}</ul>"
        else:
            fab_disp = self._format_resolved_field(detail.produto_id, "fabricante", detail.fabricante)
            fabricantes_html = (
                f"<h3>Fabricantes</h3>"
                f"<p>{fab_disp} (CNPJ: {html_lib.escape(detail.cnpj)})</p>"
            )

        # Apresentações
        ap_html = (
            "<ul>" + "".join(f"<li>{html_lib.escape(ap)}</li>" for ap in detail.apresentacoes) + "</ul>"
            if detail.apresentacoes
            else "<p>não encontrado</p>"
        )

        # Relações
        rel_lines = []
        for rel in detail.relacoes:
            if rel.direcao == "aponta_para":
                rel_lines.append(
                    f"<li><b>{rel.tipo}</b> → {html_lib.escape(rel.nome_relacionado)} "
                    f"(intercambialidade: {rel.intercambialidade})</li>"
                )
            else:
                rel_lines.append(
                    f"<li><b>{rel.tipo}</b> vinculado: {html_lib.escape(rel.nome_relacionado)} "
                    f"(intercambialidade: {rel.intercambialidade})</li>"
                )
        rel_html = f"<ul>{''.join(rel_lines)}</ul>" if rel_lines else "<p>não encontrado</p>"

        # Leitura de bula e condições em conteudo.db
        bula_sections = get_bula_sections(
            self.conteudo_db_path, detail.produto_id, detail.numero_registro
        )
        bula_map = {sec.secao: sec for sec in bula_sections}
        has_bula = bool(bula_sections)
        self.bula_badge.setVisible(has_bula)

        cond_tags = get_conditions_for_product(
            self.conteudo_db_path, detail.principio_ativo_id, detail.produto_id
        )

        def _render_bula_field(sec_key: str) -> str:
            sec = bula_map.get(sec_key)
            if sec is None:
                return f"<p><i>{html_lib.escape(BULA_PENDING_MESSAGE)}</i></p>"
            safe = html_lib.escape(sec.conteudo).replace("\n", "<br>")
            return (
                f"<p><small><i>{html_lib.escape(sec.rotulo_origem)}</i> "
                f"(data da bula: {html_lib.escape(sec.data_bula)})</small><br>{safe}</p>"
            )

        # 1. Para quê / Para quem é utilizado?
        para_quem_parts: list[str] = []
        if detail.publico_uso != "não encontrado":
            para_quem_parts.append(f"<p><b>Público:</b> {html_lib.escape(detail.publico_uso)}</p>")
        if detail.classe_terapeutica != "não encontrado":
            para_quem_parts.append(
                f"<p><b>Classe terapêutica (ANVISA):</b> {html_lib.escape(detail.classe_terapeutica)}</p>"
            )
        if cond_tags:
            chip_spans = " ".join(
                f"<span style='border:1px solid currentColor; border-radius:8px; padding:2px 8px;'>"
                f"{html_lib.escape(nome)} · <i>{html_lib.escape(rotulo)}</i></span>"
                for nome, rotulo in cond_tags
            )
            para_quem_parts.append(f"<p><b>Condições associadas:</b> {chip_spans}</p>")
        para_quem_parts.append(_render_bula_field("indicacoes"))

        extra_bula_parts: list[str] = []
        for extra_key in ("caracteristicas_farmacologicas", "advertencias_precaucoes"):
            sec = bula_map.get(extra_key)
            if sec is not None:
                safe = html_lib.escape(sec.conteudo).replace("\n", "<br>")
                extra_bula_parts.append(f"<p><b>{html_lib.escape(sec.titulo)}:</b><br>{safe}</p>")

        clinical_sections_html = (
            f"<hr>"
            f"<h3>1. Para quê / Para quem é utilizado?</h3>"
            f"{''.join(para_quem_parts)}"
            f"<h3>2. Contraindicações (quando não usar)</h3>"
            f"{_render_bula_field('contraindicacoes')}"
            f"<h3>3. Interações medicamentosas (o que não misturar)</h3>"
            f"{_render_bula_field('interacoes_medicamentosas')}"
            f"<h3>4. Reações adversas / Efeitos adversos</h3>"
            f"{_render_bula_field('reacoes_adversas')}"
            f"{''.join(extra_bula_parts)}"
        )

        # Literatura: exibir quando houver artigos em conteudo.db
        articles = get_articles_for_product(
            self.conteudo_db_path, detail.principio_ativo_id, detail.produto_id
        )
        lit_html = ""
        if articles:
            self.literature_badge.setVisible(True)
            art_items = []
            for art in articles:
                doi_part = f" | DOI: {html_lib.escape(art.doi)}" if art.doi != "não encontrado" else ""
                art_items.append(
                    f"<li>"
                    f"<a href='{html_lib.escape(art.url_artigo)}'>{html_lib.escape(art.titulo)}</a><br>"
                    f"<small>{html_lib.escape(art.autores)} — <i>{html_lib.escape(art.periodico)}</i> "
                    f"({html_lib.escape(art.ano_publicacao)}) | {html_lib.escape(art.base_origem)}: "
                    f"{html_lib.escape(art.identificador_externo)}{doi_part}</small>"
                    f"</li>"
                )
            lit_html = (
                f"<hr>"
                f"<h3>Literatura</h3>"
                f"<p><i>Estudado na literatura</i> — <b>{html_lib.escape(LITERATURE_NOTICE)}</b></p>"
                f"<ul>{''.join(art_items)}</ul>"
            )
        else:
            self.literature_badge.setVisible(False)

        pa_disp = self._format_resolved_field(detail.produto_id, "principio_ativo", detail.principio_ativo)
        cat_disp = self._format_resolved_field(
            detail.produto_id, "categoria_regulatoria", detail.categoria_regulatoria
        )
        tarja_disp = self._format_resolved_field(detail.produto_id, "tarja", detail.tarja)
        ref_disp = self._format_resolved_field(
            detail.produto_id, "referencia_texto", detail.referencia_texto
        )

        html = (
            f"<p><b>Princípio ativo:</b> {pa_disp}</p>"
            f"<p><b>Categoria regulatória:</b> {cat_disp} &nbsp;|&nbsp; "
            f"<b>Situação:</b> {html_lib.escape(detail.situacao)}</p>"
            f"<p><b>Forma farmacêutica:</b> {forma_html}<br>"
            f"<b>Via de administração:</b> {via_html}<br>"
            f"<b>Concentrações registradas:</b> {conc_html}</p>"
            f"<p><b>Registro ANVISA:</b> {html_lib.escape(detail.numero_registro)} &nbsp;|&nbsp; "
            f"<b>Processo:</b> {html_lib.escape(detail.numero_processo)}</p>"
            f"<p><b>Publicação:</b> {html_lib.escape(detail.data_publicacao)} &nbsp;|&nbsp; "
            f"<b>Vencimento (MMAAAA):</b> {html_lib.escape(detail.vencimento_mes_ano)}</p>"
            f"<p><b>Tarja (cód.):</b> {tarja_disp} &nbsp;|&nbsp; "
            f"<b>Código ATC:</b> {html_lib.escape(detail.codigo_atc)}</p>"
            f"<p><b>Referência indicada na fonte:</b> {ref_disp}</p>"
            f"{clinical_sections_html}"
            f"<hr>"
            f"{fabricantes_html}"
            f"<hr>"
            f"<h3>Apresentações</h3>{ap_html}"
            f"<hr>"
            f"<h3>Relações (referência / genérico / similar)</h3>{rel_html}"
            f"{lit_html}"
            f"<hr>"
            f"<p><small><b>Fonte:</b> <a href='{html_lib.escape(detail.url_fonte)}'>{html_lib.escape(detail.url_fonte)}</a><br>"
            f"<b>Data do documento:</b> {html_lib.escape(detail.data_documento)} &nbsp;|&nbsp; "
            f"<b>Coleta:</b> {html_lib.escape(detail.data_coleta)}</small></p>"
        )
        self.detail_body.setText(html)
        self.notes_section.setVisible(True)
        self.refresh_current_notes()
        return detail

    # ------------------------------------------------------------------
    # Favoritos, Coleções, Notas e Edição local
    # ------------------------------------------------------------------

    def toggle_current_favorite(self) -> bool:
        if self._current_detail is None:
            return False
        now_fav = toggle_favorite(
            self.biblioteca_db_path,
            "produto",
            self._current_detail.produto_id,
            self._current_detail.nome_comercial,
        )
        self.favorite_button.setText("Desfavoritar" if now_fav else "Favoritar")
        self.refresh_favorites_view()
        return now_fav

    def refresh_favorites_view(self) -> None:
        self.favorites_list.clear()
        for fav in list_favorites(self.biblioteca_db_path):
            label = f"{fav.rotulo_snapshot or f'Item #{fav.item_id}'} ({fav.tipo_item})"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, (fav.tipo_item, fav.item_id))
            self.favorites_list.addItem(item)

    def _open_selected_favorite(self) -> None:
        cur = self.favorites_list.currentItem()
        if cur is None:
            return
        tipo_item, item_id = cur.data(Qt.ItemDataRole.UserRole)
        if tipo_item == "produto":
            self.switch_page("busca")
            self.show_product_detail(int(item_id))

    def _remove_selected_favorite(self) -> None:
        cur = self.favorites_list.currentItem()
        if cur is None:
            return
        tipo_item, item_id = cur.data(Qt.ItemDataRole.UserRole)
        toggle_favorite(self.biblioteca_db_path, tipo_item, int(item_id))
        self.refresh_favorites_view()
        if self._current_detail and self._current_detail.produto_id == int(item_id):
            self.favorite_button.setText("Favoritar")

    def refresh_collections_view(self) -> None:
        self.collections_list.clear()
        for col in list_collections(self.biblioteca_db_path):
            item = QListWidgetItem(f"{col.nome} ({col.total_itens})")
            item.setData(Qt.ItemDataRole.UserRole, col.id)
            self.collections_list.addItem(item)
        if self.collections_list.count() > 0:
            self.collections_list.setCurrentRow(0)
        else:
            self.collection_items_list.clear()

    def _on_collection_selected(
        self, current: QListWidgetItem | None, _previous: QListWidgetItem | None
    ) -> None:
        self.collection_items_list.clear()
        if current is None:
            return
        col_id = int(current.data(Qt.ItemDataRole.UserRole))
        for ci in list_collection_items(self.biblioteca_db_path, col_id):
            detail = (
                get_product_detail(self.regulatorio_db_path, ci.item_id)
                if ci.tipo_item == "produto"
                else None
            )
            title = detail.nome_comercial if detail else f"{ci.tipo_item} #{ci.item_id}"
            item = QListWidgetItem(title)
            item.setData(Qt.ItemDataRole.UserRole, (col_id, ci.tipo_item, ci.item_id))
            self.collection_items_list.addItem(item)

    def _prompt_create_collection(self) -> None:
        name, ok = QInputDialog.getText(self, "Nova coleção", "Nome da coleção:")
        if ok and name.strip():
            try:
                create_collection(self.biblioteca_db_path, name.strip())
                self.refresh_collections_view()
            except Exception as exc:  # noqa: BLE001
                QMessageBox.warning(self, "Coleções", str(exc))

    def _prompt_rename_collection(self) -> None:
        cur = self.collections_list.currentItem()
        if cur is None:
            return
        col_id = int(cur.data(Qt.ItemDataRole.UserRole))
        new_name, ok = QInputDialog.getText(self, "Renomear coleção", "Novo nome:")
        if ok and new_name.strip():
            rename_collection(self.biblioteca_db_path, col_id, new_name.strip())
            self.refresh_collections_view()

    def _delete_selected_collection(self) -> None:
        cur = self.collections_list.currentItem()
        if cur is None:
            return
        col_id = int(cur.data(Qt.ItemDataRole.UserRole))
        delete_collection(self.biblioteca_db_path, col_id)
        self.refresh_collections_view()

    def prompt_add_current_to_collection(self) -> None:
        if self._current_detail is None:
            return
        cols = list_collections(self.biblioteca_db_path)
        if not cols:
            QMessageBox.information(
                self, "Coleções", "Crie uma coleção na aba Coleções antes de adicionar itens."
            )
            return
        names = [c.nome for c in cols]
        chosen, ok = QInputDialog.getItem(
            self, "Adicionar à coleção", "Escolha a coleção:", names, 0, False
        )
        if ok and chosen:
            target = next(c for c in cols if c.nome == chosen)
            add_collection_item(
                self.biblioteca_db_path, target.id, "produto", self._current_detail.produto_id
            )
            self.refresh_collections_view()

    def _open_selected_collection_item(self) -> None:
        cur = self.collection_items_list.currentItem()
        if cur is None:
            return
        _col_id, tipo_item, item_id = cur.data(Qt.ItemDataRole.UserRole)
        if tipo_item == "produto":
            self.switch_page("busca")
            self.show_product_detail(int(item_id))

    def _remove_selected_collection_item(self) -> None:
        cur = self.collection_items_list.currentItem()
        if cur is None:
            return
        col_id, tipo_item, item_id = cur.data(Qt.ItemDataRole.UserRole)
        remove_collection_item(self.biblioteca_db_path, int(col_id), tipo_item, int(item_id))
        self.refresh_collections_view()

    def refresh_current_notes(self) -> None:
        self.notes_list.clear()
        if self._current_detail is None:
            return
        for note in list_notes(self.notas_db_path, "produto", self._current_detail.produto_id):
            item = QListWidgetItem(f"[{note.atualizado_em}] {note.conteudo}")
            item.setData(Qt.ItemDataRole.UserRole, note.id)
            self.notes_list.addItem(item)

    def save_current_note(self) -> int | None:
        if self._current_detail is None:
            return None
        text = self.note_input.toPlainText().strip()
        if not text:
            return None
        nid = save_note(self.notas_db_path, "produto", self._current_detail.produto_id, text)
        self.note_input.clear()
        self.refresh_current_notes()
        return nid

    def delete_selected_note(self) -> None:
        cur = self.notes_list.currentItem()
        if cur is None:
            return
        delete_note(self.notas_db_path, int(cur.data(Qt.ItemDataRole.UserRole)))
        self.refresh_current_notes()

    def prompt_edit_current_field(self) -> None:
        if self._current_detail is None:
            return
        labels = [lbl for _, lbl in EDITABLE_PRODUCT_FIELDS]
        chosen_lbl, ok = QInputDialog.getItem(
            self, "Corrigir campo", "Escolha o campo:", labels, 0, False
        )
        if not ok or not chosen_lbl:
            return
        campo = next(k for k, lbl in EDITABLE_PRODUCT_FIELDS if lbl == chosen_lbl)
        orig_val = str(getattr(self._current_detail, campo))
        new_val, ok2 = QInputDialog.getText(
            self, f"Corrigir {chosen_lbl}", "Novo valor:", text=orig_val
        )
        if ok2 and new_val.strip():
            save_own_correction(
                self.correcoes_db_path,
                "produto",
                self._current_detail.produto_id,
                campo,
                orig_val,
                new_val.strip(),
                autor_apelido=get_user_nickname(self.biblioteca_db_path),
            )
            self.show_product_detail(self._current_detail.produto_id)

    def restore_current_original(self) -> int:
        if self._current_detail is None:
            return 0
        restored = restore_original_field(
            self.correcoes_db_path, "produto", self._current_detail.produto_id
        )
        self.show_product_detail(self._current_detail.produto_id)
        return restored

    # ------------------------------------------------------------------
    # Configurações, compartilhamento .json e backup manual
    # ------------------------------------------------------------------

    def save_nickname_from_ui(self) -> None:
        set_user_nickname(self.biblioteca_db_path, self.nickname_input.text())
        self.settings_status_label.setText("Apelido salvo em biblioteca.db.")

    def _export_corrections_dialog(self) -> None:
        dest, _ = QFileDialog.getSaveFileName(
            self, "Exportar correções (.json)", "correcoes.json", "JSON (*.json)"
        )
        if not dest:
            return
        count = export_own_corrections_json(self.correcoes_db_path, Path(dest))
        self.settings_status_label.setText(f"{count} correção(ões) própria(s) exportada(s).")

    def _import_corrections_dialog(self) -> None:
        src, _ = QFileDialog.getOpenFileName(
            self, "Importar correções (.json)", "", "JSON (*.json)"
        )
        if not src:
            return
        try:
            items = parse_corrections_package_json(Path(src))
        except PackageValidationError as exc:
            QMessageBox.warning(self, "Pacote inválido", str(exc))
            return
        dlg = _CorrectionsImportDialog(items, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            res = import_corrections_items(
                self.correcoes_db_path, items, selected_indices=dlg.selected_indices()
            )
            self.settings_status_label.setText(
                f"Importadas: {res.imported} | Duplicatas ignoradas: {res.duplicates_skipped} | "
                f"Desmarcadas: {res.ignored}."
            )
            if self._current_detail is not None:
                self.show_product_detail(self._current_detail.produto_id)

    def _export_selected_collection_dialog(self) -> None:
        cur = self.collections_list.currentItem()
        if cur is None:
            return
        col_id = int(cur.data(Qt.ItemDataRole.UserRole))
        dest, _ = QFileDialog.getSaveFileName(
            self, "Exportar coleção (.json)", "colecao.json", "JSON (*.json)"
        )
        if dest:
            export_collection_json(self.biblioteca_db_path, col_id, Path(dest))

    def _import_collection_dialog(self) -> None:
        src, _ = QFileDialog.getOpenFileName(
            self, "Importar coleção (.json)", "", "JSON (*.json)"
        )
        if not src:
            return
        try:
            import_collection_json(self.biblioteca_db_path, Path(src))
            self.refresh_collections_view()
        except PackageValidationError as exc:
            QMessageBox.warning(self, "Pacote inválido", str(exc))

    def _backup_user_data_dialog(self) -> None:
        dest_dir = QFileDialog.getExistingDirectory(self, "Escolha a pasta para salvar o backup")
        if not dest_dir:
            return
        files = backup_user_databases(self.user_data_dir, Path(dest_dir))
        self.settings_status_label.setText(f"Backup concluído: {len(files)} arquivos salvos.")

    def _restore_user_data_dialog(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Selecione arquivos de backup (biblioteca_*.db, notas_*.db, correcoes_*.db)",
            "",
            "SQLite (*.db)",
        )
        if not files:
            return
        mapping: dict[str, Path] = {}
        for fstr in files:
            fpath = Path(fstr)
            lname = fpath.name.lower()
            for kind in USER_DB_FILENAMES:
                if lname.startswith(kind):
                    mapping[kind] = fpath
        if not mapping:
            QMessageBox.warning(
                self, "Restaurar backup", "Nenhum arquivo biblioteca/notas/correcoes reconhecido."
            )
            return
        reply = QMessageBox.question(
            self,
            "Confirmar restauração",
            "Uma cópia de segurança dos arquivos atuais será guardada antes de restaurar. Continuar?",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            restored, _ = restore_user_databases(self.user_data_dir, mapping)
            self.settings_status_label.setText(
                f"Restauração concluída: {', '.join(restored)}."
            )
            self.refresh_favorites_view()
            self.refresh_collections_view()
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Erro ao restaurar", str(exc))

    def open_user_data_dir(self) -> bool:
        """Abre a pasta de dados do usuário no gerenciador de arquivos (Windows/Linux)."""
        self.user_data_dir.mkdir(parents=True, exist_ok=True)
        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.user_data_dir)))

    # ------------------------------------------------------------------
    # Bulário e atualização ANVISA
    # ------------------------------------------------------------------

    def open_current_in_bulario(self) -> str:
        """Copia o nome do medicamento e abre o Bulário ANVISA com o parâmetro nomeProduto."""
        if self._current_detail is None:
            return ""
        nome = self._current_detail.nome_comercial
        copied = nome if nome != "não encontrado" else self._current_detail.numero_registro
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(copied)
        url = f"{BULARIO_BASE_URL}?nomeProduto={urllib.parse.quote(copied)}"
        QDesktopServices.openUrl(QUrl(url))
        self.update_status_label.setText("Nome copiado! Se o site pedir, cole na busca com Ctrl+V.")
        return copied

    def trigger_anvisa_update(self) -> None:
        """Dispara checagem/atualização da ANVISA em segundo plano sem travar a interface."""
        if self._update_worker is not None and self._update_worker.isRunning():
            return
        self.update_button.setEnabled(False)
        self.update_status_label.setText("Verificando atualização da ANVISA...")

        self._update_worker = _UpdateWorker(
            db_path=self.regulatorio_db_path,
            cache_dir=self._cache_dir,
            update_fn=self._update_fn,
        )
        self._update_worker.finished_update.connect(self._on_update_finished)
        self._update_worker.start()

    def _on_update_finished(self, result: UpdateResult) -> None:
        self.update_button.setEnabled(True)
        self.refresh_anvisa_date()
        self.update_status_label.setText(result.message)
        if result.status == "updated" and self.search_input.text().strip():
            self.perform_search(self.search_input.text())

    def trigger_app_update_check(self) -> None:
        """Verifica manualmente novas versões do aplicativo no GitHub em segundo plano."""
        if self._app_update_worker is not None and self._app_update_worker.isRunning():
            return
        self.check_app_update_button.setEnabled(False)
        self.app_update_status_label.setText("Verificando atualizações do aplicativo...")

        self._app_update_worker = _AppUpdateWorker(
            check_fn=self._app_update_fn,
            current_version=APP_VERSION,
        )
        self._app_update_worker.finished_check.connect(self._on_app_update_finished)
        self._app_update_worker.start()

    def _on_app_update_finished(self, result: AppUpdateResult) -> None:
        self.check_app_update_button.setEnabled(True)
        self.app_update_status_label.setText(result.message)
        if result.status == "update_available":
            dlg = _AppUpdateDialog(result, self)
            dlg.setModal(True)
            self._app_update_dialog = dlg
            dlg.show()
