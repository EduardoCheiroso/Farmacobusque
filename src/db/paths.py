"""Resolução de caminhos compatível com Windows, Linux e PyInstaller."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIR_NAME = "EnciclopediaMedicamentos"

USER_DB_FILENAMES: dict[str, str] = {
    "biblioteca": "biblioteca.db",
    "notas": "notas.db",
    "correcoes": "correcoes.db",
}

CORE_DB_FILENAMES: dict[str, str] = {
    "regulatorio": "regulatorio.db",
    "conteudo": "conteudo.db",
}


def get_user_data_dir(
    override_dir: Path | None = None,
    platform_name: str | None = None,
) -> Path:
    """Retorna a pasta de dados do usuário conforme a Regra 13.

    - Windows: %APPDATA%\\EnciclopediaMedicamentos
    - Linux/POSIX: ~/.local/share/EnciclopediaMedicamentos (respeitando XDG_DATA_HOME)
    """
    if override_dir is not None:
        return Path(override_dir)

    plat = sys.platform if platform_name is None else platform_name
    if plat.startswith("win"):
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / APP_DIR_NAME

    xdg_data_home = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg_data_home) if xdg_data_home else Path.home() / ".local" / "share"
    return base / APP_DIR_NAME


def get_bundled_data_dir() -> Path:
    """Retorna a pasta data/ compatível com código-fonte e PyInstaller (Regra 17)."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass) / "data"
    return Path(__file__).resolve().parent.parent.parent / "data"


def get_assets_dir() -> Path:
    """Retorna a pasta assets/ compatível com código-fonte e PyInstaller (sys._MEIPASS)."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass) / "assets"
    return Path(__file__).resolve().parent.parent.parent / "assets"


def get_app_icon_path(platform_name: str | None = None) -> Path:
    """Retorna o caminho do ícone do aplicativo (.ico no Windows se existir, .png no Linux/Qt)."""
    icons_dir = get_assets_dir() / "icons"
    plat = sys.platform if platform_name is None else platform_name
    if plat.startswith("win"):
        ico_path = icons_dir / "icone-farmaco.ico"
        if ico_path.exists():
            return ico_path
    return icons_dir / "icone-farmaco.png"


def get_user_db_paths(override_dir: Path | None = None) -> dict[str, Path]:
    """Retorna os caminhos dos três bancos de dados do usuário."""
    data_dir = get_user_data_dir(override_dir=override_dir)
    return {name: data_dir / filename for name, filename in USER_DB_FILENAMES.items()}


def get_all_db_paths(
    core_dir: Path | None = None,
    user_dir: Path | None = None,
) -> dict[str, Path]:
    """Retorna os caminhos dos cinco bancos SQLite do projeto."""
    resolved_core = get_bundled_data_dir() if core_dir is None else Path(core_dir)
    paths = {name: resolved_core / filename for name, filename in CORE_DB_FILENAMES.items()}
    paths.update(get_user_db_paths(override_dir=user_dir))
    return paths
