"""Janela principal leve do Farmacobusque em PySide6 (Etapa 6)."""

from __future__ import annotations

import html as html_lib
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src.app.conteudo_repo import (
    ConditionDetailView,
    get_articles_for_product,
    get_bula_sections,
    get_condition_detail,
    search_conditions,
)
from src.app.regulatorio_repo import (
    MAX_SEARCH_RESULTS,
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
from src.db import (
    UpdateResult,
    ensure_user_databases,
    ensure_user_regulatorio_db,
    get_anvisa_data_label,
    get_bundled_data_dir,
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


class MainWindow(QMainWindow):
    """Janela principal do Farmacobusque conectada ao regulatorio.db."""

    def __init__(
        self,
        regulatorio_db_path: Path | None = None,
        conteudo_db_path: Path | None = None,
        user_data_dir: Path | None = None,
        initial_theme: str = THEME_AUTO,
        update_fn: Callable[..., UpdateResult] = update_regulatorio_from_remote,
    ) -> None:
        super().__init__()
        self.setWindowTitle("Farmacobusque — Enciclopédia de Medicamentos")
        self.resize(1120, 720)

        self._update_fn = update_fn
        self._update_worker: _UpdateWorker | None = None
        self._current_detail: ProductDetail | None = None
        self._theme_mode = initial_theme
        self.conteudo_db_path = (
            Path(conteudo_db_path)
            if conteudo_db_path is not None
            else get_bundled_data_dir() / "conteudo.db"
        )

        if regulatorio_db_path is not None:
            self.regulatorio_db_path = Path(regulatorio_db_path)
            self._cache_dir = self.regulatorio_db_path.parent / "cache"
        else:
            ensure_user_databases(override_dir=user_data_dir)
            self.regulatorio_db_path, _, _ = ensure_user_regulatorio_db(user_data_dir=user_data_dir)
            self._cache_dir = self.regulatorio_db_path.parent / "cache"

        self._nav_buttons: dict[str, QPushButton] = {}
        self._build_ui()
        self._setup_shortcuts()
        self.apply_theme(self._theme_mode)
        self.refresh_anvisa_date()
        self.perform_search("")

    def _build_ui(self) -> None:
        central = QWidget(self)
        central.setObjectName("CentralRoot")
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Barra superior de navegação
        root_layout.addWidget(self._build_top_bar())

        # 2. Conteúdo central (páginas)
        self.pages = QStackedWidget()
        self._page_indices: dict[str, int] = {}
        self._page_indices["busca"] = self.pages.addWidget(self._build_search_page())
        self._page_indices["favoritos"] = self.pages.addWidget(
            self._build_placeholder_page(
                "Favoritos",
                "Sua lista de medicamentos favoritos ficará disponível aqui na Etapa 11 "
                "(salva localmente em biblioteca.db, sem conta ou login).",
            )
        )
        self._page_indices["colecoes"] = self.pages.addWidget(
            self._build_placeholder_page(
                "Coleções",
                "Suas coleções personalizadas ficarão disponíveis aqui na Etapa 11, "
                "com suporte a exportação e importação em JSON.",
            )
        )
        self._page_indices["ajuda"] = self.pages.addWidget(
            self._build_placeholder_page(
                "Ajuda",
                "• Use Ctrl+K a qualquer momento para focar a barra de busca.\n"
                "• Pesquise por nome comercial, princípio ativo ou número de registro.\n"
                "• Use 'Abrir no Bulário ANVISA' na ficha para copiar o registro/nome e consultar a bula oficial.\n"
                "• Este programa não mostra posologia e não substitui profissional de saúde.",
            )
        )
        self._page_indices["configuracoes"] = self.pages.addWidget(self._build_settings_page())
        root_layout.addWidget(self.pages, stretch=1)

        # 3. Rodapé fixo sempre visível
        root_layout.addWidget(self._build_footer_bar())

        self.setCentralWidget(central)
        self.switch_page("busca")

    def _build_top_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(8)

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
            btn.clicked.connect(lambda _checked=False, k=key: self.switch_page(k))
            self._nav_buttons[key] = btn
            layout.addWidget(btn)

        layout.addStretch(1)

        theme_label = QLabel("Tema:")
        theme_label.setProperty("nav", True)
        layout.addWidget(theme_label)

        self.theme_selector = QComboBox()
        self.theme_selector.setObjectName("ThemeSelector")
        self.theme_selector.addItem("Automático", THEME_AUTO)
        self.theme_selector.addItem("Claro", THEME_LIGHT)
        self.theme_selector.addItem("Escuro", THEME_DARK)
        idx = self.theme_selector.findData(self._theme_mode)
        if idx >= 0:
            self.theme_selector.setCurrentIndex(idx)
        self.theme_selector.currentIndexChanged.connect(self._on_theme_changed)
        layout.addWidget(self.theme_selector)

        return bar

    def _build_search_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(10)

        # Barra de busca única
        search_row = QHBoxLayout()
        search_row.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchInput")
        self.search_input.setPlaceholderText("Pesquise o que quiser (Ctrl+K)")
        self.search_input.returnPressed.connect(lambda: self.perform_search(self.search_input.text()))
        search_row.addWidget(self.search_input, stretch=1)

        self.search_button = QPushButton("Buscar")
        self.search_button.setProperty("pill", True)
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

        # Splitter: lista de resultados + painel da ficha
        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.results_list = QListWidget()
        self.results_list.setObjectName("ResultsList")
        self.results_list.currentItemChanged.connect(self._on_result_selected)
        splitter.addWidget(self.results_list)

        self.detail_scroll = QScrollArea()
        self.detail_scroll.setObjectName("DetailScroll")
        self.detail_scroll.setWidgetResizable(True)
        self.detail_scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.detail_card = QFrame()
        self.detail_card.setObjectName("DetailCard")
        detail_layout = QVBoxLayout(self.detail_card)
        detail_layout.setSpacing(10)
        detail_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        badge_row = QHBoxLayout()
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

        self.detail_title = QLabel("Selecione um medicamento na lista para visualizar a ficha.")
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

        self.detail_scroll.setWidget(self.detail_card)
        splitter.addWidget(self.detail_scroll)
        splitter.setSizes([360, 720])

        layout.addWidget(splitter, stretch=1)
        return page

    def _build_placeholder_page(self, title: str, message: str) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)
        card = QFrame()
        card.setObjectName("InfoCard")
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(10)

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
        card_layout.setSpacing(10)

        lbl_title = QLabel("Sistema / Configurações")
        lbl_title.setObjectName("DetailTitle")
        card_layout.addWidget(lbl_title)

        self.settings_summary = QLabel(
            "Os dados pessoais (biblioteca.db, notas.db e correcoes.db) e a cópia atualizável de "
            "regulatorio.db ficam na pasta de dados do usuário, sem conta ou senha.\n"
            "Botões de backup, restauração e compartilhamento JSON serão habilitados na Etapa 11."
        )
        self.settings_summary.setWordWrap(True)
        card_layout.addWidget(self.settings_summary)
        card_layout.addStretch(1)

        layout.addWidget(card)
        layout.addStretch(1)
        return page

    def _build_footer_bar(self) -> QFrame:
        footer = QFrame()
        footer.setObjectName("FooterBar")
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(12, 8, 12, 8)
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

    def focus_search(self) -> None:
        """Atalho Ctrl+K: vai para a aba Busca e foca o campo de pesquisa."""
        self.switch_page("busca")
        self.search_input.setFocus()
        self.search_input.selectAll()

    def switch_page(self, key: str) -> None:
        """Alterna a página ativa e destaca o botão de navegação correspondente."""
        if key not in self._page_indices:
            return
        self.pages.setCurrentIndex(self._page_indices[key])
        for nav_key, btn in self._nav_buttons.items():
            btn.setProperty("active", nav_key == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _on_theme_changed(self, _index: int) -> None:
        mode = self.theme_selector.currentData()
        if isinstance(mode, str):
            self.apply_theme(mode)

    def apply_theme(self, mode: str) -> str:
        """Aplica tema centralizado (Claro, Escuro ou Automático) e retorna o tema efetivo."""
        self._theme_mode = mode
        idx = self.theme_selector.findData(mode)
        if idx >= 0 and self.theme_selector.currentIndex() != idx:
            self.theme_selector.blockSignals(True)
            self.theme_selector.setCurrentIndex(idx)
            self.theme_selector.blockSignals(False)

        app = QApplication.instance()
        qss = get_stylesheet(mode, app=app if isinstance(app, QApplication) else None)
        self.setStyleSheet(qss)
        return resolve_effective_theme(mode, app=app if isinstance(app, QApplication) else None)

    def refresh_anvisa_date(self) -> None:
        """Atualiza o rótulo de data no rodapé."""
        self.anvisa_date_label.setText(get_anvisa_data_label(self.regulatorio_db_path))

    def perform_search(self, query: str) -> int:
        """Executa busca FTS5 de medicamentos + condições sob demanda (máx. 50 itens)."""
        cond_items = (
            search_conditions(self.conteudo_db_path, query, limit=10) if query.strip() else []
        )
        remaining = max(1, MAX_SEARCH_RESULTS - len(cond_items))
        response = search_products_response(
            self.regulatorio_db_path, query, limit=remaining
        )
        items = response.items
        self.results_list.clear()

        for cond in cond_items:
            row_item = QListWidgetItem(f"[Condição] {cond.nome}")
            row_item.setData(Qt.ItemDataRole.UserRole, ("condicao", cond.condicao_id))
            self.results_list.addItem(row_item)

        for item in items:
            label = f"{item.nome_comercial} — {item.principio_ativo} ({item.categoria_regulatoria})"
            row_item = QListWidgetItem(label)
            row_item.setData(Qt.ItemDataRole.UserRole, ("produto", item.produto_id))
            self.results_list.addItem(row_item)

        total_shown = len(cond_items) + len(items)
        if total_shown == MAX_SEARCH_RESULTS:
            self.result_counter.setText(
                f"Exibindo {total_shown} resultados (limite de {MAX_SEARCH_RESULTS} por consulta; refine a busca)."
            )
        else:
            self.result_counter.setText(f"{total_shown} resultado(s) encontrado(s).")

        notices: list[str] = []
        if response.used_fuzzy and response.corrected_suggestion:
            notices.append(
                f"Busca aproximada para '{query.strip()}' (ex.: {response.corrected_suggestion})."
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
            self.bulario_button.setEnabled(False)
            self.bula_badge.setVisible(False)
            self.literature_badge.setVisible(False)
            self.detail_title.setText("Nenhum resultado encontrado.")
            self.detail_body.setText("")

        return total_shown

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

    def show_condition_detail(self, condicao_id: int) -> ConditionDetailView | None:
        """Exibe os princípios ativos associados à condição separados em bula vs. literatura."""
        self._current_detail = None
        self.bulario_button.setEnabled(False)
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
        """Carrega e exibe a ficha do medicamento no painel de detalhes."""
        self.source_badge.setText("Registro ANVISA")
        self.bula_badge.setText("Extraído automaticamente da bula")
        self.literature_badge.setText("Estudado na literatura")
        detail = get_product_detail(self.regulatorio_db_path, produto_id)
        self._current_detail = detail
        if detail is None:
            self.bulario_button.setEnabled(False)
            self.detail_title.setText("Ficha não encontrada.")
            self.detail_body.setText("")
            return None

        self.bulario_button.setEnabled(True)
        self.detail_title.setText(detail.nome_comercial)

        rel_lines = []
        for rel in detail.relacoes:
            if rel.direcao == "aponta_para":
                rel_lines.append(
                    f"<li><b>{rel.tipo}</b> → {rel.nome_relacionado} "
                    f"(intercambialidade: {rel.intercambialidade})</li>"
                )
            else:
                rel_lines.append(
                    f"<li><b>{rel.tipo}</b> vinculado: {rel.nome_relacionado} "
                    f"(intercambialidade: {rel.intercambialidade})</li>"
                )
        rel_html = f"<ul>{''.join(rel_lines)}</ul>" if rel_lines else "não encontrado"

        ap_html = (
            "<ul>" + "".join(f"<li>{ap}</li>" for ap in detail.apresentacoes) + "</ul>"
            if detail.apresentacoes
            else "não encontrado"
        )

        bula_sections = get_bula_sections(
            self.conteudo_db_path, detail.produto_id, detail.numero_registro
        )
        if bula_sections:
            self.bula_badge.setVisible(True)
            first_bula = bula_sections[0]
            sec_blocks = []
            for sec in bula_sections:
                safe_content = html_lib.escape(sec.conteudo).replace("\n", "<br>")
                sec_blocks.append(f"<p><b>{html_lib.escape(sec.titulo)}:</b><br>{safe_content}</p>")
            bula_html = (
                f"<hr>"
                f"<h3>Informações da Bula</h3>"
                f"<p><i>{html_lib.escape(first_bula.rotulo_origem)}</i> &nbsp;|&nbsp; "
                f"<b>Data da bula:</b> {html_lib.escape(first_bula.data_bula)} &nbsp;|&nbsp; "
                f"<a href='{html_lib.escape(first_bula.url_fonte)}'>Bulário ANVISA</a></p>"
                f"{''.join(sec_blocks)}"
            )
        else:
            self.bula_badge.setVisible(False)
            bula_html = (
                "<hr>"
                "<h3>Informações da Bula</h3>"
                "<p>Conteúdo de bula ainda não disponível para este medicamento. "
                "Utilize o botão <b>Abrir no Bulário ANVISA</b> para consultar o documento oficial.</p>"
            )

        articles = get_articles_for_product(
            self.conteudo_db_path, detail.principio_ativo_id, detail.produto_id
        )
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
            lit_html = (
                f"<hr>"
                f"<h3>Literatura</h3>"
                f"<p><i>{html_lib.escape(LITERATURE_NOTICE)}</i><br>"
                f"Nenhum artigo científico cadastrado para este princípio ativo.</p>"
            )

        html = (
            f"<p><b>Princípio ativo:</b> {detail.principio_ativo}</p>"
            f"<p><b>Categoria regulatória:</b> {detail.categoria_regulatoria} &nbsp;|&nbsp; "
            f"<b>Situação:</b> {detail.situacao}</p>"
            f"<p><b>Fabricante:</b> {detail.fabricante} (CNPJ: {detail.cnpj})</p>"
            f"<p><b>Registro ANVISA:</b> {detail.numero_registro} &nbsp;|&nbsp; "
            f"<b>Processo:</b> {detail.numero_processo}</p>"
            f"<p><b>Publicação:</b> {detail.data_publicacao} &nbsp;|&nbsp; "
            f"<b>Vencimento (MMAAAA):</b> {detail.vencimento_mes_ano}</p>"
            f"<p><b>Tarja (cód.):</b> {detail.tarja} &nbsp;|&nbsp; "
            f"<b>Código ATC:</b> {detail.codigo_atc}</p>"
            f"<p><b>Referência indicada na fonte:</b> {detail.referencia_texto}</p>"
            f"<p><b>Apresentações:</b> {ap_html}</p>"
            f"<p><b>Relações (referência / genérico / similar):</b> {rel_html}</p>"
            f"<hr>"
            f"<p><b>Fonte:</b> <a href='{detail.url_fonte}'>{detail.url_fonte}</a><br>"
            f"<b>Data do documento:</b> {detail.data_documento} &nbsp;|&nbsp; "
            f"<b>Coleta:</b> {detail.data_coleta}</p>"
            f"{bula_html}"
            f"{lit_html}"
        )
        self.detail_body.setText(html)
        return detail

    def open_current_in_bulario(self) -> str:
        """Copia registro/nome para a área de transferência e abre o Bulário Eletrônico da ANVISA."""
        if self._current_detail is None:
            return ""
        copied = (
            self._current_detail.numero_registro
            if self._current_detail.numero_registro != "não encontrado"
            else self._current_detail.nome_comercial
        )
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(copied)
        url = self._current_detail.url_bulario or BULARIO_BASE_URL
        QDesktopServices.openUrl(QUrl(url))
        self.update_status_label.setText(f"Copiado '{copied}' para consulta no Bulário ANVISA.")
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
        if result.status == "updated":
            self.perform_search(self.search_input.text())
