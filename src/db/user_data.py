"""Camada de dados pessoais do usuário (biblioteca.db, notas.db e correcoes.db) — Etapa 11.

Sem contas, login ou senha. Nunca altera regulatorio.db nem conteudo.db.
Compatível com Windows e Linux via pathlib.
"""

from __future__ import annotations

import gc
import hashlib
import json
import shutil
import sqlite3
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from src.db.connection import check_integrity, connect
from src.db.migrations import init_database
from src.db.paths import USER_DB_FILENAMES

PACKAGE_VERSION = 1
CORRECTIONS_PACKAGE_TYPE = "farmacobusque_correcoes"
COLLECTION_PACKAGE_TYPE = "farmacobusque_colecao"
SOURCE_CHANGED_NOTICE = "A fonte mudou desde a sua edição; confira"


class PackageValidationError(ValueError):
    """Erro levantado quando um pacote JSON de importação é inválido ou malformado."""


@dataclass(frozen=True)
class FavoriteItem:
    id: int
    tipo_item: str
    item_id: int
    rotulo_snapshot: str
    criado_em: str


@dataclass(frozen=True)
class CollectionInfo:
    id: int
    nome: str
    descricao: str
    criado_em: str
    atualizado_em: str
    total_itens: int = 0


@dataclass(frozen=True)
class CollectionItem:
    id: int
    colecao_id: int
    tipo_item: str
    item_id: int
    ordem: int
    adicionado_em: str


@dataclass(frozen=True)
class NoteItem:
    id: int
    tipo_registro: str
    registro_id: int
    titulo: str
    conteudo: str
    criado_em: str
    atualizado_em: str


@dataclass(frozen=True)
class CorrectionItem:
    id: int
    tipo_registro: str
    registro_id: int
    campo: str
    hash_valor_original: str
    valor_original: str
    valor_corrigido: str
    data: str
    autor_apelido: str
    origem: str
    status: str


@dataclass(frozen=True)
class ResolvedField:
    """Resultado da resolução de um campo com prioridade: própria > importada > original."""

    value: str
    is_edited: bool
    origem: str  # 'propria', 'importada', 'original'
    badge_text: str | None
    source_changed: bool
    source_changed_notice: str | None
    correction_id: int | None = None


@dataclass(frozen=True)
class ImportCorrectionsResult:
    imported: int
    duplicates_skipped: int
    ignored: int


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def compute_text_hash(text: str | None) -> str:
    """Calcula hash SHA-256 determinístico para detectar mudança no texto original da fonte."""
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


@contextmanager
def _open_connection(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Abre conexão SQLite com transação automática e fechamento explícito (compatível com Windows)."""
    conn = connect(db_path)
    try:
        with conn:
            yield conn
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Configurações / Apelido (biblioteca.db)
# ---------------------------------------------------------------------------


def get_config(biblioteca_db: Path, chave: str, default: str = "") -> str:
    init_database(biblioteca_db, "biblioteca")
    with _open_connection(biblioteca_db) as conn:
        row = conn.execute("SELECT valor FROM configuracao WHERE chave = ?;", (chave,)).fetchone()
        return str(row["valor"]) if row is not None else default


def set_config(biblioteca_db: Path, chave: str, valor: str) -> None:
    init_database(biblioteca_db, "biblioteca")
    now = _now_iso()
    with _open_connection(biblioteca_db) as conn:
        conn.execute(
            """
            INSERT INTO configuracao (chave, valor, atualizado_em)
            VALUES (?, ?, ?)
            ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor, atualizado_em = excluded.atualizado_em;
            """,
            (chave, valor, now),
        )


def get_user_nickname(biblioteca_db: Path) -> str:
    nick = get_config(biblioteca_db, "autor_apelido", "").strip()
    return nick if nick else "Você"


def set_user_nickname(biblioteca_db: Path, apelido: str) -> None:
    set_config(biblioteca_db, "autor_apelido", apelido.strip())


# ---------------------------------------------------------------------------
# Favoritos (biblioteca.db)
# ---------------------------------------------------------------------------


def is_favorite(biblioteca_db: Path, tipo_item: str, item_id: int) -> bool:
    init_database(biblioteca_db, "biblioteca")
    with _open_connection(biblioteca_db) as conn:
        row = conn.execute(
            "SELECT 1 FROM favorito WHERE tipo_item = ? AND item_id = ? LIMIT 1;",
            (tipo_item, int(item_id)),
        ).fetchone()
        return row is not None


def toggle_favorite(
    biblioteca_db: Path, tipo_item: str, item_id: int, rotulo_snapshot: str = ""
) -> bool:
    """Alterna favorito e retorna True se passou a ser favorito, False se removido."""
    init_database(biblioteca_db, "biblioteca")
    with _open_connection(biblioteca_db) as conn:
        existing = conn.execute(
            "SELECT id FROM favorito WHERE tipo_item = ? AND item_id = ?;",
            (tipo_item, int(item_id)),
        ).fetchone()
        if existing is not None:
            conn.execute("DELETE FROM favorito WHERE id = ?;", (existing["id"],))
            return False
        conn.execute(
            "INSERT INTO favorito (tipo_item, item_id, rotulo_snapshot, criado_em) VALUES (?, ?, ?, ?);",
            (tipo_item, int(item_id), rotulo_snapshot.strip(), _now_iso()),
        )
        return True


def list_favorites(biblioteca_db: Path) -> list[FavoriteItem]:
    init_database(biblioteca_db, "biblioteca")
    with _open_connection(biblioteca_db) as conn:
        rows = conn.execute(
            "SELECT id, tipo_item, item_id, COALESCE(rotulo_snapshot, '') AS rotulo_snapshot, criado_em "
            "FROM favorito ORDER BY criado_em DESC, id DESC;"
        ).fetchall()
    return [
        FavoriteItem(
            id=int(r["id"]),
            tipo_item=str(r["tipo_item"]),
            item_id=int(r["item_id"]),
            rotulo_snapshot=str(r["rotulo_snapshot"]),
            criado_em=str(r["criado_em"]),
        )
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Coleções (biblioteca.db)
# ---------------------------------------------------------------------------


def create_collection(biblioteca_db: Path, nome: str, descricao: str = "") -> int:
    clean_name = nome.strip()
    if not clean_name:
        raise ValueError("Nome da coleção não pode ser vazio.")
    init_database(biblioteca_db, "biblioteca")
    now = _now_iso()
    with _open_connection(biblioteca_db) as conn:
        cur = conn.execute(
            "INSERT INTO colecao (nome, descricao, criado_em, atualizado_em) VALUES (?, ?, ?, ?);",
            (clean_name, descricao.strip(), now, now),
        )
        return int(cur.lastrowid)


def rename_collection(biblioteca_db: Path, colecao_id: int, novo_nome: str) -> None:
    clean_name = novo_nome.strip()
    if not clean_name:
        raise ValueError("Novo nome da coleção não pode ser vazio.")
    init_database(biblioteca_db, "biblioteca")
    with _open_connection(biblioteca_db) as conn:
        conn.execute(
            "UPDATE colecao SET nome = ?, atualizado_em = ? WHERE id = ?;",
            (clean_name, _now_iso(), int(colecao_id)),
        )


def delete_collection(biblioteca_db: Path, colecao_id: int) -> None:
    init_database(biblioteca_db, "biblioteca")
    with _open_connection(biblioteca_db) as conn:
        conn.execute("DELETE FROM colecao WHERE id = ?;", (int(colecao_id),))


def list_collections(biblioteca_db: Path) -> list[CollectionInfo]:
    init_database(biblioteca_db, "biblioteca")
    with _open_connection(biblioteca_db) as conn:
        rows = conn.execute(
            """
            SELECT
                c.id, c.nome, COALESCE(c.descricao, '') AS descricao, c.criado_em, c.atualizado_em,
                COUNT(ci.id) AS total_itens
            FROM colecao c
            LEFT JOIN colecao_item ci ON ci.colecao_id = c.id
            GROUP BY c.id
            ORDER BY c.nome;
            """
        ).fetchall()
    return [
        CollectionInfo(
            id=int(r["id"]),
            nome=str(r["nome"]),
            descricao=str(r["descricao"]),
            criado_em=str(r["criado_em"]),
            atualizado_em=str(r["atualizado_em"]),
            total_itens=int(r["total_itens"]),
        )
        for r in rows
    ]


def add_collection_item(biblioteca_db: Path, colecao_id: int, tipo_item: str, item_id: int) -> None:
    init_database(biblioteca_db, "biblioteca")
    with _open_connection(biblioteca_db) as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO colecao_item (colecao_id, tipo_item, item_id, ordem, adicionado_em)
            VALUES (
                ?, ?, ?,
                COALESCE((SELECT MAX(ordem) + 1 FROM colecao_item WHERE colecao_id = ?), 1),
                ?
            );
            """,
            (int(colecao_id), tipo_item, int(item_id), int(colecao_id), _now_iso()),
        )
        conn.execute(
            "UPDATE colecao SET atualizado_em = ? WHERE id = ?;", (_now_iso(), int(colecao_id))
        )


def remove_collection_item(
    biblioteca_db: Path, colecao_id: int, tipo_item: str, item_id: int
) -> None:
    init_database(biblioteca_db, "biblioteca")
    with _open_connection(biblioteca_db) as conn:
        conn.execute(
            "DELETE FROM colecao_item WHERE colecao_id = ? AND tipo_item = ? AND item_id = ?;",
            (int(colecao_id), tipo_item, int(item_id)),
        )


def list_collection_items(biblioteca_db: Path, colecao_id: int) -> list[CollectionItem]:
    init_database(biblioteca_db, "biblioteca")
    with _open_connection(biblioteca_db) as conn:
        rows = conn.execute(
            """
            SELECT id, colecao_id, tipo_item, item_id, ordem, adicionado_em
            FROM colecao_item
            WHERE colecao_id = ?
            ORDER BY ordem ASC, id ASC;
            """,
            (int(colecao_id),),
        ).fetchall()
    return [
        CollectionItem(
            id=int(r["id"]),
            colecao_id=int(r["colecao_id"]),
            tipo_item=str(r["tipo_item"]),
            item_id=int(r["item_id"]),
            ordem=int(r["ordem"]),
            adicionado_em=str(r["adicionado_em"]),
        )
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Notas pessoais (notas.db)
# ---------------------------------------------------------------------------


def list_notes(notas_db: Path, tipo_registro: str, registro_id: int) -> list[NoteItem]:
    init_database(notas_db, "notas")
    with _open_connection(notas_db) as conn:
        rows = conn.execute(
            """
            SELECT id, tipo_registro, registro_id, COALESCE(titulo, '') AS titulo,
                   conteudo, criado_em, atualizado_em
            FROM nota
            WHERE tipo_registro = ? AND registro_id = ?
            ORDER BY atualizado_em DESC, id DESC;
            """,
            (tipo_registro, int(registro_id)),
        ).fetchall()
    return [
        NoteItem(
            id=int(r["id"]),
            tipo_registro=str(r["tipo_registro"]),
            registro_id=int(r["registro_id"]),
            titulo=str(r["titulo"]),
            conteudo=str(r["conteudo"]),
            criado_em=str(r["criado_em"]),
            atualizado_em=str(r["atualizado_em"]),
        )
        for r in rows
    ]


def save_note(
    notas_db: Path,
    tipo_registro: str,
    registro_id: int,
    conteudo: str,
    titulo: str = "",
    note_id: int | None = None,
) -> int:
    clean_body = conteudo.strip()
    if not clean_body:
        raise ValueError("O conteúdo da nota não pode ser vazio.")
    init_database(notas_db, "notas")
    now = _now_iso()
    with _open_connection(notas_db) as conn:
        if note_id is not None:
            conn.execute(
                "UPDATE nota SET titulo = ?, conteudo = ?, atualizado_em = ? WHERE id = ?;",
                (titulo.strip(), clean_body, now, int(note_id)),
            )
            return int(note_id)
        cur = conn.execute(
            """
            INSERT INTO nota (tipo_registro, registro_id, titulo, conteudo, criado_em, atualizado_em)
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (tipo_registro, int(registro_id), titulo.strip(), clean_body, now, now),
        )
        return int(cur.lastrowid)


def delete_note(notas_db: Path, note_id: int) -> None:
    init_database(notas_db, "notas")
    with _open_connection(notas_db) as conn:
        conn.execute("DELETE FROM nota WHERE id = ?;", (int(note_id),))


# ---------------------------------------------------------------------------
# Edição local e resolução de prioridade (correcoes.db)
# ---------------------------------------------------------------------------


def save_own_correction(
    correcoes_db: Path,
    tipo_registro: str,
    registro_id: int,
    campo: str,
    valor_original: str,
    valor_corrigido: str,
    autor_apelido: str = "Você",
) -> int:
    """Grava correção própria preservando intactos regulatorio.db e conteudo.db."""
    clean_new = valor_corrigido.strip()
    if not clean_new:
        raise ValueError("O valor corrigido não pode ser vazio.")
    init_database(correcoes_db, "correcoes")
    now = _now_iso()
    apelido = autor_apelido.strip() or "Você"
    orig_hash = compute_text_hash(valor_original)

    with _open_connection(correcoes_db) as conn:
        # Desativa correção própria anterior do mesmo campo sem perder histórico
        conn.execute(
            """
            UPDATE correcao
            SET status = 'ignorada'
            WHERE tipo_registro = ? AND registro_id = ? AND campo = ?
              AND origem = 'propria' AND status = 'ativa';
            """,
            (tipo_registro, int(registro_id), campo),
        )
        cur = conn.execute(
            """
            INSERT INTO correcao (
                tipo_registro, registro_id, campo, hash_valor_original,
                valor_original, valor_corrigido, data, autor_apelido, origem, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'propria', 'ativa');
            """,
            (
                tipo_registro,
                int(registro_id),
                campo,
                orig_hash,
                valor_original,
                clean_new,
                now,
                apelido,
            ),
        )
        return int(cur.lastrowid)


def restore_original_field(
    correcoes_db: Path, tipo_registro: str, registro_id: int, campo: str | None = None
) -> int:
    """Restaura exibição original marcando correções ativas como 'ignorada'."""
    init_database(correcoes_db, "correcoes")
    with _open_connection(correcoes_db) as conn:
        if campo is not None:
            cur = conn.execute(
                """
                UPDATE correcao SET status = 'ignorada'
                WHERE tipo_registro = ? AND registro_id = ? AND campo = ? AND status = 'ativa';
                """,
                (tipo_registro, int(registro_id), campo),
            )
        else:
            cur = conn.execute(
                """
                UPDATE correcao SET status = 'ignorada'
                WHERE tipo_registro = ? AND registro_id = ? AND status = 'ativa';
                """,
                (tipo_registro, int(registro_id)),
            )
        return int(cur.rowcount)


def resolve_field_value(
    correcoes_db: Path | None,
    tipo_registro: str,
    registro_id: int,
    campo: str,
    current_original_value: str,
) -> ResolvedField:
    """Resolve valor do campo com prioridade: correção própria > importada > original."""
    if correcoes_db is None or not Path(correcoes_db).exists():
        return ResolvedField(
            value=current_original_value,
            is_edited=False,
            origem="original",
            badge_text=None,
            source_changed=False,
            source_changed_notice=None,
        )

    with _open_connection(Path(correcoes_db)) as conn:
        row = conn.execute(
            """
            SELECT *
            FROM correcao
            WHERE tipo_registro = ? AND registro_id = ? AND campo = ? AND status = 'ativa'
            ORDER BY CASE WHEN origem = 'propria' THEN 0 ELSE 1 END, id DESC
            LIMIT 1;
            """,
            (tipo_registro, int(registro_id), campo),
        ).fetchone()

    if row is None:
        return ResolvedField(
            value=current_original_value,
            is_edited=False,
            origem="original",
            badge_text=None,
            source_changed=False,
            source_changed_notice=None,
        )

    origem = str(row["origem"])
    badge = "editado por você" if origem == "propria" else f"corrigido por {row['autor_apelido']}"
    current_hash = compute_text_hash(current_original_value)
    changed = current_hash != str(row["hash_valor_original"])

    return ResolvedField(
        value=str(row["valor_corrigido"]),
        is_edited=True,
        origem=origem,
        badge_text=badge,
        source_changed=changed,
        source_changed_notice=SOURCE_CHANGED_NOTICE if changed else None,
        correction_id=int(row["id"]),
    )


def has_active_corrections(correcoes_db: Path | None, tipo_registro: str, registro_id: int) -> bool:
    if correcoes_db is None or not Path(correcoes_db).exists():
        return False
    with _open_connection(Path(correcoes_db)) as conn:
        row = conn.execute(
            """
            SELECT 1 FROM correcao
            WHERE tipo_registro = ? AND registro_id = ? AND status = 'ativa'
            LIMIT 1;
            """,
            (tipo_registro, int(registro_id)),
        ).fetchone()
        return row is not None


# ---------------------------------------------------------------------------
# Compartilhamento seguro em JSON (nunca .db, nunca executa código)
# ---------------------------------------------------------------------------


def export_own_corrections_json(correcoes_db: Path, dest_path: Path) -> int:
    """Exporta APENAS correções próprias ativas em .json versionado (sem favoritos/notas)."""
    init_database(correcoes_db, "correcoes")
    with _open_connection(correcoes_db) as conn:
        rows = conn.execute(
            """
            SELECT tipo_registro, registro_id, campo, hash_valor_original,
                   valor_original, valor_corrigido, data, autor_apelido
            FROM correcao
            WHERE origem = 'propria' AND status = 'ativa'
            ORDER BY id ASC;
            """
        ).fetchall()

    items = [
        {
            "tipo_registro": str(r["tipo_registro"]),
            "registro_id": int(r["registro_id"]),
            "campo": str(r["campo"]),
            "hash_valor_original": str(r["hash_valor_original"]),
            "valor_original": str(r["valor_original"]),
            "valor_corrigido": str(r["valor_corrigido"]),
            "data": str(r["data"]),
            "autor_apelido": str(r["autor_apelido"]),
        }
        for r in rows
    ]
    payload = {
        "tipo": CORRECTIONS_PACKAGE_TYPE,
        "versao": PACKAGE_VERSION,
        "exportado_em": _now_iso(),
        "correcoes": items,
    }
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(items)


def parse_corrections_package_json(src_path: Path) -> list[dict[str, object]]:
    """Lê e valida estritamente o esquema de um pacote .json de correções."""
    try:
        raw_text = Path(src_path).read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PackageValidationError(f"Arquivo JSON inválido: {exc}") from exc

    if not isinstance(data, dict):
        raise PackageValidationError("Raiz do pacote JSON deve ser um objeto.")
    if data.get("tipo") != CORRECTIONS_PACKAGE_TYPE:
        raise PackageValidationError("Tipo de pacote JSON inválido para correções.")
    if data.get("versao") != PACKAGE_VERSION:
        raise PackageValidationError(f"Versão de pacote não suportada: {data.get('versao')}.")
    correcoes = data.get("correcoes")
    if not isinstance(correcoes, list):
        raise PackageValidationError("Campo 'correcoes' deve ser uma lista.")

    required_str = (
        "tipo_registro",
        "campo",
        "hash_valor_original",
        "valor_original",
        "valor_corrigido",
        "data",
        "autor_apelido",
    )
    validated: list[dict[str, object]] = []
    for idx, item in enumerate(correcoes):
        if not isinstance(item, dict):
            raise PackageValidationError(f"Item #{idx + 1} não é um objeto válido.")
        reg_id = item.get("registro_id")
        if not isinstance(reg_id, int) or isinstance(reg_id, bool):
            raise PackageValidationError(f"Item #{idx + 1}: 'registro_id' deve ser inteiro.")
        entry: dict[str, object] = {"registro_id": reg_id}
        for key in required_str:
            val = item.get(key)
            if not isinstance(val, str) or not val.strip():
                raise PackageValidationError(f"Item #{idx + 1}: campo obrigatório '{key}' ausente ou inválido.")
            entry[key] = val.strip()
        validated.append(entry)
    return validated


def import_corrections_items(
    correcoes_db: Path,
    items: list[dict[str, object]],
    selected_indices: set[int] | None = None,
) -> ImportCorrectionsResult:
    """Importa correções escolhidas como origem='importada', unindo duplicatas sem apagar nada."""
    init_database(correcoes_db, "correcoes")
    imported = 0
    duplicates = 0
    ignored = 0

    with _open_connection(correcoes_db) as conn:
        for idx, item in enumerate(items):
            if selected_indices is not None and idx not in selected_indices:
                ignored += 1
                continue

            dup = conn.execute(
                """
                SELECT 1 FROM correcao
                WHERE tipo_registro = ? AND registro_id = ? AND campo = ?
                  AND hash_valor_original = ? AND valor_corrigido = ? AND autor_apelido = ?
                LIMIT 1;
                """,
                (
                    item["tipo_registro"],
                    item["registro_id"],
                    item["campo"],
                    item["hash_valor_original"],
                    item["valor_corrigido"],
                    item["autor_apelido"],
                ),
            ).fetchone()
            if dup is not None:
                duplicates += 1
                continue

            conn.execute(
                """
                INSERT INTO correcao (
                    tipo_registro, registro_id, campo, hash_valor_original,
                    valor_original, valor_corrigido, data, autor_apelido, origem, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'importada', 'ativa');
                """,
                (
                    item["tipo_registro"],
                    item["registro_id"],
                    item["campo"],
                    item["hash_valor_original"],
                    item["valor_original"],
                    item["valor_corrigido"],
                    item["data"],
                    item["autor_apelido"],
                ),
            )
            imported += 1

    return ImportCorrectionsResult(
        imported=imported, duplicates_skipped=duplicates, ignored=ignored
    )


def export_collection_json(biblioteca_db: Path, colecao_id: int, dest_path: Path) -> int:
    """Exporta uma coleção escolhida em .json versionado (itens sem notas)."""
    init_database(biblioteca_db, "biblioteca")
    with _open_connection(biblioteca_db) as conn:
        col = conn.execute(
            "SELECT id, nome, COALESCE(descricao, '') AS descricao FROM colecao WHERE id = ?;",
            (int(colecao_id),),
        ).fetchone()
        if col is None:
            raise ValueError("Coleção não encontrada.")
        items = conn.execute(
            "SELECT tipo_item, item_id, ordem FROM colecao_item WHERE colecao_id = ? ORDER BY ordem, id;",
            (int(colecao_id),),
        ).fetchall()

    payload = {
        "tipo": COLLECTION_PACKAGE_TYPE,
        "versao": PACKAGE_VERSION,
        "exportado_em": _now_iso(),
        "colecao": {
            "nome": str(col["nome"]),
            "descricao": str(col["descricao"]),
            "itens": [
                {
                    "tipo_item": str(r["tipo_item"]),
                    "item_id": int(r["item_id"]),
                    "ordem": int(r["ordem"]),
                }
                for r in items
            ],
        },
    }
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(items)


def import_collection_json(biblioteca_db: Path, src_path: Path) -> tuple[str, int]:
    """Importa uma coleção .json validada sem apagar dados existentes."""
    try:
        data = json.loads(Path(src_path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PackageValidationError(f"Arquivo JSON inválido: {exc}") from exc

    if not isinstance(data, dict) or data.get("tipo") != COLLECTION_PACKAGE_TYPE:
        raise PackageValidationError("Tipo de pacote JSON inválido para coleção.")
    if data.get("versao") != PACKAGE_VERSION:
        raise PackageValidationError(f"Versão de pacote não suportada: {data.get('versao')}.")
    col_data = data.get("colecao")
    if not isinstance(col_data, dict):
        raise PackageValidationError("Campo 'colecao' inválido.")
    nome = col_data.get("nome")
    descricao = col_data.get("descricao", "")
    itens = col_data.get("itens")
    if not isinstance(nome, str) or not nome.strip():
        raise PackageValidationError("Nome da coleção ausente no pacote.")
    if not isinstance(descricao, str) or not isinstance(itens, list):
        raise PackageValidationError("Descrição ou lista de itens inválida no pacote.")

    valid_tipos = {"principio_ativo", "produto", "artigo"}
    parsed_items: list[tuple[str, int, int]] = []
    for idx, it in enumerate(itens):
        if not isinstance(it, dict):
            raise PackageValidationError(f"Item #{idx + 1} inválido.")
        t_item = it.get("tipo_item")
        i_id = it.get("item_id")
        ordem = it.get("ordem", idx + 1)
        if t_item not in valid_tipos or not isinstance(i_id, int) or isinstance(i_id, bool):
            raise PackageValidationError(f"Item #{idx + 1} com tipo_item ou item_id inválido.")
        parsed_items.append((str(t_item), int(i_id), int(ordem) if isinstance(ordem, int) else idx + 1))

    init_database(biblioteca_db, "biblioteca")
    now = _now_iso()
    added = 0
    with _open_connection(biblioteca_db) as conn:
        existing = conn.execute("SELECT id FROM colecao WHERE nome = ?;", (nome.strip(),)).fetchone()
        if existing is not None:
            col_id = int(existing["id"])
        else:
            col_id = int(
                conn.execute(
                    "INSERT INTO colecao (nome, descricao, criado_em, atualizado_em) VALUES (?, ?, ?, ?);",
                    (nome.strip(), descricao.strip(), now, now),
                ).lastrowid
            )
        for t_item, i_id, ordem in parsed_items:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO colecao_item (colecao_id, tipo_item, item_id, ordem, adicionado_em)
                VALUES (?, ?, ?, ?, ?);
                """,
                (col_id, t_item, i_id, ordem, now),
            )
            if cur.rowcount > 0:
                added += 1

    return nome.strip(), added


# ---------------------------------------------------------------------------
# Backup e restauração dos 3 bancos do usuário
# ---------------------------------------------------------------------------


def _sqlite_backup_file(src_db: Path, dst_db: Path) -> None:
    dst_db.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(str(src_db))) as src_conn:
        with closing(sqlite3.connect(str(dst_db))) as dst_conn:
            src_conn.backup(dst_conn)


def _remove_sqlite_sidecars(db_path: Path) -> None:
    """Remove arquivos auxiliares residuais (-wal/-shm) após o fechamento das conexões."""
    for suffix in ("-wal", "-shm"):
        sidecar = Path(f"{db_path}{suffix}")
        try:
            sidecar.unlink(missing_ok=True)
        except OSError:
            pass


def _replace_database_file(tmp: Path, target: Path, max_attempts: int = 5) -> None:
    """Substitui target por tmp garantindo liberação de handles no Windows."""
    gc.collect()
    _remove_sqlite_sidecars(tmp)
    _remove_sqlite_sidecars(target)

    last_error: PermissionError | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            tmp.replace(target)
            _remove_sqlite_sidecars(target)
            return
        except PermissionError as exc:
            last_error = exc
            gc.collect()
            _remove_sqlite_sidecars(tmp)
            _remove_sqlite_sidecars(target)
            if attempt < max_attempts:
                time.sleep(0.05 * attempt)

    tmp.unlink(missing_ok=True)
    assert last_error is not None
    raise last_error


def backup_user_databases(user_data_dir: Path, dest_dir: Path) -> list[Path]:
    """Copia biblioteca.db, notas.db e correcoes.db com data no nome para dest_dir."""
    user_dir = Path(user_data_dir)
    out_dir = Path(dest_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    created: list[Path] = []

    for db_kind, filename in USER_DB_FILENAMES.items():
        src = user_dir / filename
        if not src.exists():
            init_database(src, db_kind)
        dst = out_dir / f"{db_kind}_{stamp}.db"
        _sqlite_backup_file(src, dst)
        created.append(dst)

    return created


def restore_user_databases(
    user_data_dir: Path,
    backup_files: dict[str, Path],
) -> tuple[list[str], Path]:
    """Guarda cópia de segurança dos bancos atuais e restaura os arquivos selecionados.

    backup_files mapeia db_kind ('biblioteca', 'notas', 'correcoes') -> caminho do arquivo .db.
    Retorna (lista_restaurados, pasta_copia_seguranca).
    """
    user_dir = Path(user_data_dir)
    user_dir.mkdir(parents=True, exist_ok=True)

    # 1. Valida integridade de cada arquivo de backup antes de tocar nos dados atuais
    for db_kind, bpath in backup_files.items():
        if db_kind not in USER_DB_FILENAMES:
            raise ValueError(f"Banco desconhecido para restauração: {db_kind}")
        path = Path(bpath)
        if not path.exists():
            raise FileNotFoundError(f"Arquivo de backup não encontrado: {path.name}")
        with closing(connect(path)) as conn:
            if check_integrity(conn) != ["ok"]:
                raise ValueError(f"Arquivo de backup corrompido: {path.name}")

    # 2. Guarda cópia de segurança dos arquivos atuais antes de sobrescrever
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    safety_dir = user_dir / "backups" / f"pre_restore_{stamp}"
    safety_dir.mkdir(parents=True, exist_ok=True)
    for db_kind, filename in USER_DB_FILENAMES.items():
        current = user_dir / filename
        if current.exists():
            _sqlite_backup_file(current, safety_dir / filename)

    # 3. Restaura atomicamente e aplica migrações
    restored: list[str] = []
    for db_kind, bpath in backup_files.items():
        target = user_dir / USER_DB_FILENAMES[db_kind]
        tmp = target.with_suffix(".db.tmp")
        shutil.copy2(Path(bpath), tmp)
        _replace_database_file(tmp, target)
        init_database(target, db_kind)
        restored.append(db_kind)

    return restored, safety_dir
