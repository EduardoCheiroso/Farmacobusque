"""Testes automatizados 100% offline da biblioteca pessoal, correções, JSON e backup (Etapa 11)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtGui import QDesktopServices  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from src.app.main_window import MainWindow  # noqa: E402
from src.db import (  # noqa: E402
    SOURCE_CHANGED_NOTICE,
    PackageValidationError,
    add_collection_item,
    backup_user_databases,
    check_foreign_keys,
    check_integrity,
    connect,
    create_collection,
    delete_collection,
    delete_note,
    ensure_user_databases,
    export_collection_json,
    export_own_corrections_json,
    get_user_nickname,
    import_collection_json,
    import_corrections_items,
    init_database,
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
)


def test_favorites_collections_notes_and_nickname(tmp_path: Path) -> None:
    """Valida favoritos, coleções (CRUD), notas (CRUD) e apelido nos bancos isolados."""
    paths = ensure_user_databases(override_dir=tmp_path)
    bib = paths["biblioteca"]
    notas = paths["notas"]

    # Apelido opcional
    assert get_user_nickname(bib) == "Você"
    set_user_nickname(bib, "Dra. Ana")
    assert get_user_nickname(bib) == "Dra. Ana"

    # Favoritos
    assert toggle_favorite(bib, "produto", 10, "[FICTÍCIO] MedA") is True
    assert is_favorite(bib, "produto", 10) is True
    assert len(list_favorites(bib)) == 1
    assert toggle_favorite(bib, "produto", 10) is False
    assert is_favorite(bib, "produto", 10) is False

    # Coleções
    cid = create_collection(bib, "Cardiologia", "Lista de referência")
    rename_collection(bib, cid, "Cardio Clínica")
    add_collection_item(bib, cid, "produto", 10)
    add_collection_item(bib, cid, "produto", 20)
    assert len(list_collection_items(bib, cid)) == 2
    remove_collection_item(bib, cid, "produto", 10)
    assert len(list_collection_items(bib, cid)) == 1
    assert list_collections(bib)[0].nome == "Cardio Clínica"
    delete_collection(bib, cid)
    assert list_collections(bib) == []

    # Notas pessoais
    nid = save_note(notas, "produto", 10, "[FICTÍCIO] Nota inicial")
    save_note(notas, "produto", 10, "[FICTÍCIO] Nota editada", note_id=nid)
    notes = list_notes(notas, "produto", 10)
    assert len(notes) == 1 and notes[0].conteudo == "[FICTÍCIO] Nota editada"
    delete_note(notas, nid)
    assert list_notes(notas, "produto", 10) == []


def test_corrections_priority_and_source_change_detection(tmp_path: Path) -> None:
    """Valida prioridade (própria > importada > original), restauração e aviso de fonte alterada."""
    paths = ensure_user_databases(override_dir=tmp_path)
    corr = paths["correcoes"]

    # 1. Sem correção -> original
    r0 = resolve_field_value(corr, "produto", 1, "tarja", "Tarja Vermelha")
    assert r0.value == "Tarja Vermelha" and not r0.is_edited and r0.origem == "original"

    # 2. Importa correção de colega -> prevalece sobre original
    colega_pkg = tmp_path / "colega.json"
    colega_corr_db = tmp_path / "colega_corr.db"
    save_own_correction(
        colega_corr_db, "produto", 1, "tarja", "Tarja Vermelha", "Tarja Vermelha (Colega)", "Dr. Carlos"
    )
    export_own_corrections_json(colega_corr_db, colega_pkg)
    items = parse_corrections_package_json(colega_pkg)
    import_corrections_items(corr, items)

    r1 = resolve_field_value(corr, "produto", 1, "tarja", "Tarja Vermelha")
    assert r1.value == "Tarja Vermelha (Colega)"
    assert r1.origem == "importada"
    assert r1.badge_text == "corrigido por Dr. Carlos"
    assert r1.source_changed is False

    # 3. Correção própria -> prevalece sobre a importada!
    save_own_correction(
        corr, "produto", 1, "tarja", "Tarja Vermelha", "Tarja Vermelha (Minha Revisão)", "Dra. Ana"
    )
    r2 = resolve_field_value(corr, "produto", 1, "tarja", "Tarja Vermelha")
    assert r2.value == "Tarja Vermelha (Minha Revisão)"
    assert r2.origem == "propria"
    assert r2.badge_text == "editado por você"
    assert r2.source_changed is False

    # 4. Fonte muda após atualização -> exibe aviso obrigatório
    r3 = resolve_field_value(corr, "produto", 1, "tarja", "Tarja Preta (Atualizada ANVISA)")
    assert r3.source_changed is True
    assert r3.source_changed_notice == SOURCE_CHANGED_NOTICE

    # 5. Restaurar original -> volta para o valor atual da fonte
    restore_original_field(corr, "produto", 1, "tarja")
    r4 = resolve_field_value(corr, "produto", 1, "tarja", "Tarja Preta (Atualizada ANVISA)")
    assert r4.value == "Tarja Preta (Atualizada ANVISA)" and not r4.is_edited


def test_json_sharing_security_no_favorites_or_notes_and_validation(tmp_path: Path) -> None:
    """Valida exportação/importação JSON de correções e coleções, duplicatas e JSON malformado."""
    paths = ensure_user_databases(override_dir=tmp_path)
    bib, notas, corr = paths["biblioteca"], paths["notas"], paths["correcoes"]

    # Popula favorito, nota e correção própria
    toggle_favorite(bib, "produto", 99, "[FICTÍCIO] Segredo Favorito")
    save_note(notas, "produto", 99, "[FICTÍCIO] Nota Privada Secreta")
    save_own_correction(corr, "produto", 99, "tarja", "Orig", "Corrigido Próprio", "Ana")

    pkg_path = tmp_path / "pacote_correcoes.json"
    count = export_own_corrections_json(corr, pkg_path)
    assert count == 1

    raw_text = pkg_path.read_text(encoding="utf-8")
    assert "Segredo Favorito" not in raw_text
    assert "Nota Privada Secreta" not in raw_text
    parsed_json = json.loads(raw_text)
    assert parsed_json["versao"] == 1
    assert len(parsed_json["correcoes"]) == 1

    # Importação em outro banco: une duplicatas e nunca apaga dados existentes
    dest_corr = tmp_path / "dest_corr.db"
    save_own_correction(dest_corr, "produto", 55, "fabricante", "Lab X", "Lab Y", "Outro")
    items = parse_corrections_package_json(pkg_path)
    res1 = import_corrections_items(dest_corr, items)
    assert res1.imported == 1 and res1.duplicates_skipped == 0
    res2 = import_corrections_items(dest_corr, items)
    assert res2.imported == 0 and res2.duplicates_skipped == 1
    # Dado existente preservado
    assert resolve_field_value(dest_corr, "produto", 55, "fabricante", "Lab X").value == "Lab Y"

    # JSON malformado é rejeitado com erro claro
    bad_json = tmp_path / "malformado.json"
    bad_json.write_text('{"tipo": "invalido", "versao": 99}', encoding="utf-8")
    with pytest.raises(PackageValidationError):
        parse_corrections_package_json(bad_json)

    # Exportar/importar coleção sem notas
    cid = create_collection(bib, "Psiquiatria", "Uso clínico")
    add_collection_item(bib, cid, "produto", 99)
    col_pkg = tmp_path / "colecao.json"
    assert export_collection_json(bib, cid, col_pkg) == 1
    assert "Nota Privada Secreta" not in col_pkg.read_text(encoding="utf-8")

    dest_bib = tmp_path / "dest_bib.db"
    nome_imp, added = import_collection_json(dest_bib, col_pkg)
    assert nome_imp == "Psiquiatria" and added == 1


def test_backup_and_restore_user_databases_with_safety_copy_and_integrity(tmp_path: Path) -> None:
    """Valida backup com data no nome, restauração com cópia de segurança prévia e PRAGMAs."""
    user_dir = tmp_path / "user_data"
    paths = ensure_user_databases(override_dir=user_dir)
    toggle_favorite(paths["biblioteca"], "produto", 7, "[FICTÍCIO] MedBackup")
    save_note(paths["notas"], "produto", 7, "[FICTÍCIO] Nota no backup")
    save_own_correction(paths["correcoes"], "produto", 7, "tarja", "A", "B", "Ana")

    backup_dir = tmp_path / "meus_backups"
    created = backup_user_databases(user_dir, backup_dir)
    assert len(created) == 3

    # Altera dados atuais após o backup
    toggle_favorite(paths["biblioteca"], "produto", 7)
    assert is_favorite(paths["biblioteca"], "produto", 7) is False

    # Restaura a partir do backup
    mapping = {}
    for p in created:
        for kind in ("biblioteca", "notas", "correcoes"):
            if p.name.startswith(kind):
                mapping[kind] = p
    restored, safety_dir = restore_user_databases(user_dir, mapping)
    assert set(restored) == {"biblioteca", "notas", "correcoes"}
    assert safety_dir.exists()
    assert (safety_dir / "biblioteca.db").exists()
    assert is_favorite(paths["biblioteca"], "produto", 7) is True

    # Integridade e FKs OK nos 3 bancos restaurados
    for db_path in paths.values():
        with connect(db_path) as conn:
            assert check_integrity(conn) == ["ok"]
            assert check_foreign_keys(conn) == []


def test_main_window_user_features_offscreen(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Valida Favoritos, Notas, Edição local com aviso de mudança e Abrir pasta de dados na UI."""
    reg_db = tmp_path / "regulatorio.db"
    init_database(reg_db, "regulatorio")
    with connect(reg_db) as conn:
        fid = conn.execute(
            "INSERT INTO fonte (nome, url, data_documento, data_coleta) VALUES (?, ?, ?, ?)",
            ("[FICTÍCIO] ANVISA", "https://ficticio.example.invalid/anvisa", "2026-12-23", "2026-12-23"),
        ).lastrowid
        pid = conn.execute(
            "INSERT INTO produto (co_seq_produto, nome_comercial, nome_normalizado, principio_ativo_texto, tarja, fonte_id) "
            "VALUES (8001, '[FICTÍCIO] MedUI', 'ficticio medui', 'substancia teste', 'Tarja Original', ?)",
            (fid,),
        ).lastrowid
        conn.execute(
            "INSERT INTO registro (produto_id, numero_registro, situacao, fonte_id) VALUES (?, '100008001', 'Ativo', ?)",
            (pid, fid),
        )

    app = QApplication.instance() or QApplication([])
    win = MainWindow(regulatorio_db_path=reg_db, user_data_dir=tmp_path / "user")
    win.perform_search("MedUI")
    app.processEvents()

    # Favoritar e checar aba Favoritos
    assert win.toggle_current_favorite() is True
    assert win.favorites_list.count() == 1

    # Salvar nota pessoal
    win.note_input.setPlainText("[FICTÍCIO] Conferir interação")
    assert win.save_current_note() is not None
    assert win.notes_list.count() == 1

    # Aplicar correção própria e validar selo + detecção de mudança na fonte
    save_own_correction(
        win.correcoes_db_path, "produto", pid, "tarja", "Tarja Original", "Tarja Revisada", "Ana"
    )
    win.show_product_detail(pid)
    assert "Tarja Revisada" in win.detail_body.text()
    assert "editado por você" in win.detail_body.text()
    assert win.restore_original_button.isEnabled()

    # Simula mudança na fonte (regulatorio.db) -> aviso aparece na ficha
    with connect(reg_db) as conn:
        conn.execute("UPDATE produto SET tarja = 'Tarja Mudou Na Fonte' WHERE id = ?;", (pid,))
    win.show_product_detail(pid)
    assert SOURCE_CHANGED_NOTICE in win.detail_body.text()

    # Restaurar original
    win.restore_current_original()
    assert "Tarja Mudou Na Fonte" in win.detail_body.text()
    assert not win.restore_original_button.isEnabled()

    # Abrir pasta de dados
    opened: list[str] = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda u: opened.append(u.toLocalFile()) or True)
    assert win.open_user_data_dir() is True
    assert len(opened) == 1

    win.close()
