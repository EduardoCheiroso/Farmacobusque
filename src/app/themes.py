"""Módulo centralizado de temas QSS do Farmacobusque (Claro, Escuro e Automático).

Nenhuma cor deve ser espalhada fora deste arquivo.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

THEME_LIGHT = "claro"
THEME_DARK = "escuro"
THEME_AUTO = "automatico"
VALID_THEMES = (THEME_LIGHT, THEME_DARK, THEME_AUTO)

_FONT_STACK = '"Inter", "Segoe UI", "Noto Sans", "Liberation Sans", sans-serif'

LIGHT_QSS = f"""
QWidget {{
    font-family: {_FONT_STACK};
    font-size: 13px;
}}

QMainWindow, QWidget#CentralRoot {{
    background-color: #FFD9C0;
    color: #1C1917;
}}

QFrame#TopBar {{
    background-color: #BD0000;
    border: none;
    padding: 8px 16px;
}}

QLabel#AppTitle {{
    color: #FFFFFF;
    font-size: 17px;
    font-weight: 700;
    letter-spacing: 0.3px;
    padding-right: 16px;
}}

QFrame#TopBar QPushButton[nav="true"] {{
    background-color: transparent;
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 0.35);
    border-radius: 16px;
    padding: 6px 15px;
    font-weight: 600;
}}

QFrame#TopBar QPushButton[nav="true"]:hover {{
    background-color: rgba(255, 255, 255, 0.18);
    border: 1px solid #FFFFFF;
}}

QFrame#TopBar QPushButton[nav="true"][active="true"] {{
    background-color: #FFFFFF;
    color: #BD0000;
    border: 1px solid #FFFFFF;
}}

QFrame#TopBar QPushButton#ThemeToggleButton {{
    background-color: transparent;
    color: #FFFFFF;
    border: 1px solid #FFFFFF;
    border-radius: 16px;
    padding: 6px 14px;
    font-weight: 600;
}}

QFrame#TopBar QPushButton#ThemeToggleButton:hover {{
    background-color: rgba(255, 255, 255, 0.18);
}}

/* Tela inicial limpa (Hero) */
QLabel#HeroTitle {{
    color: #7A0000;
    font-size: 32px;
    font-weight: 800;
    letter-spacing: -0.5px;
}}

QLabel#HeroSubtitle {{
    color: #6B2C16;
    font-size: 14px;
    font-weight: 500;
}}

QLabel#HeroHint {{
    color: #7C3D26;
    font-size: 12px;
}}

QLineEdit#HeroSearchInput {{
    background-color: #FFFFFF;
    color: #1C1917;
    border: 2px solid #BD0000;
    border-radius: 24px;
    padding: 11px 20px;
    font-size: 15px;
    min-height: 24px;
}}

QLineEdit#HeroSearchInput:focus {{
    border: 2px solid #8F0000;
}}

QPushButton#HeroSearchButton {{
    background-color: #BD0000;
    color: #FFFFFF;
    border: 2px solid #BD0000;
    border-radius: 24px;
    padding: 11px 26px;
    font-size: 14px;
    font-weight: 700;
    min-height: 24px;
}}

QPushButton#HeroSearchButton:hover {{
    background-color: #9A0000;
    border-color: #9A0000;
}}

/* Barra de busca na tela de resultados */
QLineEdit#SearchInput {{
    background-color: #FFFFFF;
    color: #1C1917;
    border: 2px solid #BD0000;
    border-radius: 20px;
    padding: 8px 18px;
    font-size: 14px;
}}

QPushButton[pill="true"] {{
    background-color: #FFFFFF;
    color: #BD0000;
    border: 1px solid #BD0000;
    border-radius: 16px;
    padding: 7px 15px;
    font-weight: 600;
}}

QPushButton[pill="true"]:hover {{
    background-color: #BD0000;
    color: #FFFFFF;
}}

QPushButton[pill="true"]:disabled {{
    background-color: #F5E6DD;
    color: #B08080;
    border-color: #D8B4A0;
}}

QPushButton[accent="true"] {{
    background-color: #BD0000;
    color: #FFFFFF;
    border: 1px solid #BD0000;
    border-radius: 16px;
    padding: 7px 16px;
    font-weight: 600;
}}

QPushButton[accent="true"]:hover {{
    background-color: #9A0000;
    border-color: #9A0000;
}}

QPushButton[accent="true"]:disabled {{
    background-color: #C48A8A;
    border-color: #C48A8A;
    color: #FFFFFF;
}}

QSplitter::handle {{
    background-color: transparent;
    width: 8px;
}}

QListWidget#ResultsList {{
    background-color: #FFFFFF;
    color: #1C1917;
    border: 1px solid #E2B89B;
    border-radius: 12px;
    padding: 6px;
    outline: none;
}}

QListWidget#ResultsList::item {{
    padding: 10px 12px;
    border-bottom: 1px solid #F5E8DE;
    border-radius: 8px;
}}

QListWidget#ResultsList::item:hover {{
    background-color: #FFF4EC;
}}

QListWidget#ResultsList::item:selected {{
    background-color: #BD0000;
    color: #FFFFFF;
}}

QScrollArea#DetailScroll {{
    background-color: transparent;
    border: none;
}}

QFrame#DetailCard, QFrame#InfoCard {{
    background-color: #FFFFFF;
    color: #1C1917;
    border: 1px solid #E2B89B;
    border-radius: 14px;
    padding: 20px;
}}

QFrame#DetailCard QLabel, QFrame#InfoCard QLabel {{
    color: #1C1917;
}}

QFrame#DetailCard QLabel#SourceBadge {{
    background-color: #BD0000;
    color: #FFFFFF;
    border: 1px solid #BD0000;
    border-radius: 11px;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 700;
}}

QFrame#DetailCard QLabel#BulaBadge {{
    background-color: #FFF0E6;
    color: #BD0000;
    border: 1px solid #BD0000;
    border-radius: 11px;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 700;
}}

QFrame#DetailCard QLabel#LitBadge {{
    background-color: #FFFFFF;
    color: #BD0000;
    border: 1px solid #BD0000;
    border-radius: 11px;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 700;
}}

QFrame#DetailCard QLabel#DetailTitle, QFrame#InfoCard QLabel#DetailTitle {{
    font-size: 20px;
    font-weight: 800;
    color: #1C1917;
}}

QLabel#ResultCounter {{
    color: #5C1A00;
    font-weight: 600;
    padding: 2px 4px;
}}

QLabel#SearchNotice {{
    background-color: #FFFFFF;
    color: #BD0000;
    border: 1px solid #BD0000;
    border-radius: 10px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
}}

QTextEdit, QLineEdit {{
    background-color: #FFFFFF;
    color: #1C1917;
    border: 1px solid #D8B4A0;
    border-radius: 10px;
    padding: 6px 10px;
}}

QFrame#FooterBar {{
    background-color: #BD0000;
    border: none;
    padding: 8px 16px;
}}

QFrame#FooterBar QLabel#DisclaimerLabel {{
    color: #FFFFFF;
    font-size: 11px;
}}

QFrame#FooterBar QLabel#AnvisaDateLabel {{
    color: #FFFFFF;
    font-size: 12px;
    font-weight: 700;
}}

QFrame#FooterBar QLabel#UpdateStatusLabel {{
    color: #FFFFFF;
    font-size: 11px;
}}

QFrame#FooterBar QPushButton#UpdateButton {{
    background-color: #FFFFFF;
    color: #BD0000;
    border: 1px solid #FFFFFF;
    border-radius: 15px;
    padding: 6px 16px;
    font-weight: 700;
}}

QFrame#FooterBar QPushButton#UpdateButton:hover {{
    background-color: #FFEAE0;
}}

QFrame#FooterBar QPushButton#UpdateButton:disabled {{
    background-color: #E8D5D5;
    color: #7A3B3B;
}}
"""

DARK_QSS = f"""
QWidget {{
    font-family: {_FONT_STACK};
    font-size: 13px;
}}

QMainWindow, QWidget#CentralRoot {{
    background: qradialgradient(
        cx: 0.5, cy: 0.35, radius: 0.85,
        fx: 0.5, fy: 0.35,
        stop: 0 #8E4A92,
        stop: 0.55 #141B3A,
        stop: 1 #0E0B16
    );
    color: #FFFFFF;
}}

QFrame#TopBar {{
    background-color: #E61F93;
    border: none;
    padding: 8px 16px;
}}

QLabel#AppTitle {{
    color: #FFFFFF;
    font-size: 17px;
    font-weight: 700;
    letter-spacing: 0.3px;
    padding-right: 16px;
}}

QFrame#TopBar QPushButton[nav="true"] {{
    background-color: rgba(14, 11, 22, 0.25);
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 0.45);
    border-radius: 16px;
    padding: 6px 15px;
    font-weight: 600;
}}

QFrame#TopBar QPushButton[nav="true"]:hover {{
    background-color: rgba(20, 27, 58, 0.65);
    border: 1px solid #FFFFFF;
}}

QFrame#TopBar QPushButton[nav="true"][active="true"] {{
    background-color: #141B3A;
    color: #FFFFFF;
    border: 1px solid #FFFFFF;
}}

QFrame#TopBar QPushButton#ThemeToggleButton {{
    background-color: #141B3A;
    color: #FFFFFF;
    border: 1px solid #FFFFFF;
    border-radius: 16px;
    padding: 6px 14px;
    font-weight: 600;
}}

QFrame#TopBar QPushButton#ThemeToggleButton:hover {{
    background-color: #242E5C;
}}

/* Tela inicial limpa (Hero) */
QLabel#HeroTitle {{
    color: #FFFFFF;
    font-size: 32px;
    font-weight: 800;
    letter-spacing: -0.5px;
}}

QLabel#HeroSubtitle {{
    color: #F2D7F5;
    font-size: 14px;
    font-weight: 500;
}}

QLabel#HeroHint {{
    color: #D7C6E0;
    font-size: 12px;
}}

QLineEdit#HeroSearchInput {{
    background-color: #181A26;
    color: #FFFFFF;
    border: 2px solid #E61F93;
    border-radius: 24px;
    padding: 11px 20px;
    font-size: 15px;
    min-height: 24px;
}}

QLineEdit#HeroSearchInput:focus {{
    border: 2px solid #FF5CB8;
}}

QPushButton#HeroSearchButton {{
    background-color: #E61F93;
    color: #FFFFFF;
    border: 2px solid #E61F93;
    border-radius: 24px;
    padding: 11px 26px;
    font-size: 14px;
    font-weight: 700;
    min-height: 24px;
}}

QPushButton#HeroSearchButton:hover {{
    background-color: #C7157D;
    border-color: #C7157D;
}}

QLineEdit#SearchInput {{
    background-color: #181A26;
    color: #FFFFFF;
    border: 2px solid #E61F93;
    border-radius: 20px;
    padding: 8px 18px;
    font-size: 14px;
}}

QPushButton[pill="true"] {{
    background-color: #141B3A;
    color: #FFFFFF;
    border: 1px solid #E61F93;
    border-radius: 16px;
    padding: 7px 15px;
    font-weight: 600;
}}

QPushButton[pill="true"]:hover {{
    background-color: #E61F93;
    color: #FFFFFF;
}}

QPushButton[pill="true"]:disabled {{
    background-color: #1D2136;
    color: #7D839E;
    border-color: #3A3F59;
}}

QPushButton[accent="true"] {{
    background-color: #E61F93;
    color: #FFFFFF;
    border: 1px solid #E61F93;
    border-radius: 16px;
    padding: 7px 16px;
    font-weight: 600;
}}

QPushButton[accent="true"]:hover {{
    background-color: #C7157D;
    border-color: #C7157D;
}}

QPushButton[accent="true"]:disabled {{
    background-color: #6B3658;
    border-color: #6B3658;
    color: #CCCCCC;
}}

QSplitter::handle {{
    background-color: transparent;
    width: 8px;
}}

QListWidget#ResultsList {{
    background-color: #181A26;
    color: #F5F5F7;
    border: 1px solid #353952;
    border-radius: 12px;
    padding: 6px;
    outline: none;
}}

QListWidget#ResultsList::item {{
    padding: 10px 12px;
    border-bottom: 1px solid #262A3E;
    border-radius: 8px;
}}

QListWidget#ResultsList::item:hover {{
    background-color: #23273B;
}}

QListWidget#ResultsList::item:selected {{
    background-color: #E61F93;
    color: #FFFFFF;
}}

QScrollArea#DetailScroll {{
    background-color: transparent;
    border: none;
}}

QFrame#DetailCard, QFrame#InfoCard {{
    background-color: #181A26;
    color: #F5F5F7;
    border: 1px solid #353952;
    border-radius: 14px;
    padding: 20px;
}}

QFrame#DetailCard QLabel, QFrame#InfoCard QLabel {{
    color: #F5F5F7;
}}

QFrame#DetailCard QLabel#SourceBadge {{
    background-color: #E61F93;
    color: #FFFFFF;
    border: 1px solid #E61F93;
    border-radius: 11px;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 700;
}}

QFrame#DetailCard QLabel#BulaBadge {{
    background-color: #141B3A;
    color: #FFFFFF;
    border: 1px solid #E61F93;
    border-radius: 11px;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 700;
}}

QFrame#DetailCard QLabel#LitBadge {{
    background-color: #0E0B16;
    color: #FFFFFF;
    border: 1px solid #E61F93;
    border-radius: 11px;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 700;
}}

QFrame#DetailCard QLabel#DetailTitle, QFrame#InfoCard QLabel#DetailTitle {{
    font-size: 20px;
    font-weight: 800;
    color: #FFFFFF;
}}

QLabel#ResultCounter {{
    color: #FFFFFF;
    font-weight: 600;
    padding: 2px 4px;
}}

QLabel#SearchNotice {{
    background-color: #181A26;
    color: #FFFFFF;
    border: 1px solid #E61F93;
    border-radius: 10px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
}}

QTextEdit, QLineEdit {{
    background-color: #141826;
    color: #F5F5F7;
    border: 1px solid #353952;
    border-radius: 10px;
    padding: 6px 10px;
}}

QFrame#FooterBar {{
    background-color: #E61F93;
    border: none;
    padding: 8px 16px;
}}

QFrame#FooterBar QLabel#DisclaimerLabel {{
    color: #FFFFFF;
    font-size: 11px;
}}

QFrame#FooterBar QLabel#AnvisaDateLabel {{
    color: #FFFFFF;
    font-size: 12px;
    font-weight: 700;
}}

QFrame#FooterBar QLabel#UpdateStatusLabel {{
    color: #FFFFFF;
    font-size: 11px;
}}

QFrame#FooterBar QPushButton#UpdateButton {{
    background-color: #141B3A;
    color: #FFFFFF;
    border: 1px solid #FFFFFF;
    border-radius: 15px;
    padding: 6px 16px;
    font-weight: 700;
}}

QFrame#FooterBar QPushButton#UpdateButton:hover {{
    background-color: #242E5C;
}}

QFrame#FooterBar QPushButton#UpdateButton:disabled {{
    background-color: #3A3F59;
    color: #CCCCCC;
}}
"""


def resolve_effective_theme(mode: str, app: QApplication | None = None) -> str:
    """Resolve 'claro', 'escuro' ou 'automatico' para o tema efetivo ('claro' ou 'escuro')."""
    normalized = (mode or THEME_AUTO).strip().lower()
    if normalized == THEME_LIGHT:
        return THEME_LIGHT
    if normalized == THEME_DARK:
        return THEME_DARK

    qt_app = app or QApplication.instance()
    if isinstance(qt_app, QApplication):
        hints = qt_app.styleHints()
        if hints is not None and hints.colorScheme() == Qt.ColorScheme.Dark:
            return THEME_DARK
    return THEME_LIGHT


def get_stylesheet(mode: str, app: QApplication | None = None) -> str:
    """Retorna o QSS completo para o modo de tema solicitado."""
    effective = resolve_effective_theme(mode, app=app)
    return DARK_QSS if effective == THEME_DARK else LIGHT_QSS
