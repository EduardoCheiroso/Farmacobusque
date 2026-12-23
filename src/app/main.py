"""Ponto de entrada da interface gráfica do Farmacobusque."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMainWindow

from src.db.migrations import ensure_user_databases


class MainWindow(QMainWindow):
    """Janela principal vazia (Etapa 2)."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Farmacobusque")
        self.resize(800, 600)


def main(argv: list[str] | None = None, user_data_dir: Path | None = None) -> int:
    """Inicializa bancos do usuário e inicia o loop principal do aplicativo."""
    ensure_user_databases(override_dir=user_data_dir)
    args = sys.argv if argv is None else argv
    app = QApplication.instance() or QApplication(args)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
