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
    padding: 6px 12px;
}}

QLabel#AppTitle {{
    color: #FFFFFF;
    font-size: 16px;
    font-weight: 700;
    padding-right: 12px;
}}

QPushButton[nav="true"] {{
    background-color: transparent;
    color: #FFFFFF;
    border: 1px solid transparent;
    border-radius: 14px;
    padding: 6px 12px;
    font-weight: 600;
}}

QPushButton[nav="true"]:hover {{
    background-color: rgba(255, 255, 255, 0.18);
}}

QPushButton[nav="true"][active="true"] {{
    background-color: #FFFFFF;
    color: #BD0000;
}}

QComboBox#ThemeSelector {{
    background-color: #FFFFFF;
    color: #BD0000;
    border: 1px solid #FFFFFF;
    border-radius: 14px;
    padding: 4px 10px;
    font-weight: 600;
    min-width: 115px;
}}

QComboBox#ThemeSelector QAbstractItemView {{
    background-color: #FFFFFF;
    color: #1C1917;
    selection-background-color: #BD0000;
    selection-color: #FFFFFF;
}}

QLineEdit#SearchInput {{
    background-color: #FFFFFF;
    color: #1C1917;
    border: 2px solid #BD0000;
    border-radius: 18px;
    padding: 8px 16px;
    font-size: 14px;
}}

QPushButton[pill="true"] {{
    background-color: #FFFFFF;
    color: #BD0000;
    border: 1px solid #BD0000;
    border-radius: 16px;
    padding: 7px 16px;
    font-weight: 600;
}}

QPushButton[pill="true"]:hover {{
    background-color: #BD0000;
    color: #FFFFFF;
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
}}

QPushButton[accent="true"]:disabled {{
    background-color: #C48A8A;
    border-color: #C48A8A;
}}

QListWidget#ResultsList {{
    background-color: #FFFFFF;
    color: #1C1917;
    border: 1px solid #E2B89B;
    border-radius: 10px;
    padding: 4px;
}}

QListWidget#ResultsList::item {{
    padding: 8px 10px;
    border-bottom: 1px solid #F3E4D8;
    border-radius: 6px;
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
    border-radius: 12px;
    padding: 16px;
}}

QFrame#DetailCard QLabel, QFrame#InfoCard QLabel {{
    color: #1C1917;
}}

QLabel#SourceBadge {{
    background-color: #BD0000;
    color: #FFFFFF;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}}

QLabel#BulaBadge {{
    background-color: #FFD9C0;
    color: #BD0000;
    border: 1px solid #BD0000;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}}

QLabel#LitBadge {{
    background-color: #FFFFFF;
    color: #BD0000;
    border: 1px solid #BD0000;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}}

QLabel#DetailTitle {{
    font-size: 18px;
    font-weight: 700;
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
    border-radius: 8px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 600;
}}

QFrame#FooterBar {{
    background-color: #BD0000;
    border: none;
    padding: 8px 12px;
}}

QLabel#DisclaimerLabel {{
    color: #FFFFFF;
    font-size: 11px;
}}

QLabel#AnvisaDateLabel {{
    color: #FFFFFF;
    font-size: 12px;
    font-weight: 600;
}}

QLabel#UpdateStatusLabel {{
    color: #FFFFFF;
    font-size: 11px;
}}

QPushButton#UpdateButton {{
    background-color: #FFFFFF;
    color: #BD0000;
    border: none;
    border-radius: 14px;
    padding: 6px 14px;
    font-weight: 700;
}}

QPushButton#UpdateButton:disabled {{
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
    padding: 6px 12px;
}}

QLabel#AppTitle {{
    color: #FFFFFF;
    font-size: 16px;
    font-weight: 700;
    padding-right: 12px;
}}

QPushButton[nav="true"] {{
    background-color: transparent;
    color: #FFFFFF;
    border: 1px solid transparent;
    border-radius: 14px;
    padding: 6px 12px;
    font-weight: 600;
}}

QPushButton[nav="true"]:hover {{
    background-color: rgba(255, 255, 255, 0.2);
}}

QPushButton[nav="true"][active="true"] {{
    background-color: #141B3A;
    color: #FFFFFF;
    border: 1px solid #FFFFFF;
}}

QComboBox#ThemeSelector {{
    background-color: #141B3A;
    color: #FFFFFF;
    border: 1px solid #FFFFFF;
    border-radius: 14px;
    padding: 4px 10px;
    font-weight: 600;
    min-width: 115px;
}}

QComboBox#ThemeSelector QAbstractItemView {{
    background-color: #181A24;
    color: #FFFFFF;
    selection-background-color: #E61F93;
    selection-color: #FFFFFF;
}}

QLineEdit#SearchInput {{
    background-color: #181A24;
    color: #FFFFFF;
    border: 2px solid #E61F93;
    border-radius: 18px;
    padding: 8px 16px;
    font-size: 14px;
}}

QPushButton[pill="true"] {{
    background-color: #E61F93;
    color: #FFFFFF;
    border: 1px solid #FFFFFF;
    border-radius: 16px;
    padding: 7px 16px;
    font-weight: 600;
}}

QPushButton[pill="true"]:hover {{
    background-color: #C7157D;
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
}}

QPushButton[accent="true"]:disabled {{
    background-color: #7D4466;
    border-color: #7D4466;
}}

QListWidget#ResultsList {{
    background-color: #181A24;
    color: #F5F5F7;
    border: 1px solid #353952;
    border-radius: 10px;
    padding: 4px;
}}

QListWidget#ResultsList::item {{
    padding: 8px 10px;
    border-bottom: 1px solid #262A3E;
    border-radius: 6px;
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
    background-color: #181A24;
    color: #F5F5F7;
    border: 1px solid #353952;
    border-radius: 12px;
    padding: 16px;
}}

QFrame#DetailCard QLabel, QFrame#InfoCard QLabel {{
    color: #F5F5F7;
}}

QLabel#SourceBadge {{
    background-color: #E61F93;
    color: #FFFFFF;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}}

QLabel#BulaBadge {{
    background-color: #141B3A;
    color: #FFFFFF;
    border: 1px solid #E61F93;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}}

QLabel#LitBadge {{
    background-color: #0E0B16;
    color: #FFFFFF;
    border: 1px solid #E61F93;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}}

QLabel#DetailTitle {{
    font-size: 18px;
    font-weight: 700;
    color: #FFFFFF;
}}

QLabel#ResultCounter {{
    color: #FFFFFF;
    font-weight: 600;
    padding: 2px 4px;
}}

QLabel#SearchNotice {{
    background-color: #181A24;
    color: #FFFFFF;
    border: 1px solid #E61F93;
    border-radius: 8px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 600;
}}

QFrame#FooterBar {{
    background-color: #E61F93;
    border: none;
    padding: 8px 12px;
}}

QLabel#DisclaimerLabel {{
    color: #FFFFFF;
    font-size: 11px;
}}

QLabel#AnvisaDateLabel {{
    color: #FFFFFF;
    font-size: 12px;
    font-weight: 600;
}}

QLabel#UpdateStatusLabel {{
    color: #FFFFFF;
    font-size: 11px;
}}

QPushButton#UpdateButton {{
    background-color: #141B3A;
    color: #FFFFFF;
    border: 1px solid #FFFFFF;
    border-radius: 14px;
    padding: 6px 14px;
    font-weight: 700;
}}

QPushButton#UpdateButton:disabled {{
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
