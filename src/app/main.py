"""Ponto de entrada da interface gráfica do Farmacobusque."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QMainWindow


class MainWindow(QMainWindow):
    """Janela principal vazia (Etapa 2)."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Farmacobusque")
        self.resize(800, 600)


def main(argv: list[str] | None = None) -> int:
    """Inicia o loop principal do aplicativo."""
    args = sys.argv if argv is None else argv
    app = QApplication.instance() or QApplication(args)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
