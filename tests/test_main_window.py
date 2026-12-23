"""Teste automatizado da janela principal PySide6 (Etapa 2)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtWidgets import QApplication  # noqa: E402

from src.app.main import MainWindow  # noqa: E402


def test_main_window_opens_and_closes() -> None:
    """Garante que a janela principal abre e fecha sem erro."""
    app = QApplication.instance() or QApplication([])
    window = MainWindow()

    window.show()
    app.processEvents()
    assert window.isVisible()

    closed = window.close()
    app.processEvents()
    assert closed is True
    assert not window.isVisible()
