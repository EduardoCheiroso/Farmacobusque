"""Ponto de entrada da interface gráfica do Farmacobusque."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from src.app.main_window import MainWindow
from src.db import (
    ensure_user_databases,
    ensure_user_regulatorio_db,
    get_app_icon_path,
    get_bundled_data_dir,
)


def main(argv: list[str] | None = None, user_data_dir: Path | None = None) -> int:
    """Inicializa bancos do usuário, cópia de regulatorio.db e abre a janela principal."""
    ensure_user_databases(override_dir=user_data_dir)
    reg_db_path, _, _ = ensure_user_regulatorio_db(user_data_dir=user_data_dir)
    cont_db_path = get_bundled_data_dir() / "conteudo.db"

    args = sys.argv if argv is None else argv
    app = QApplication.instance() or QApplication(args)
    icon_path = get_app_icon_path()
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    window = MainWindow(
        regulatorio_db_path=reg_db_path,
        conteudo_db_path=cont_db_path,
        user_data_dir=user_data_dir,
    )
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
