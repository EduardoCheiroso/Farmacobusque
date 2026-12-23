"""Serviço de gestão e atualização incremental de regulatorio.db (Etapa 5).

Desacoplado da interface gráfica (PySide6). Nunca altera biblioteca.db, notas.db ou correcoes.db.
"""

from __future__ import annotations

import csv
import hashlib
import shutil
import sqlite3
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from src.db.connection import check_foreign_keys, check_integrity, connect
from src.db.fts import rebuild_fts_index
from src.db.migrations import init_database
from src.db.paths import get_bundled_data_dir, get_user_data_dir
from src.pipeline.anvisa.download import ANVISA_CSV_URL, BULARIO_BASE_URL
from src.pipeline.anvisa.normalize import (
    clean_text,
    map_categoria_relacao,
    normalize_cnpj,
    normalize_key,
    parse_anvisa_date,
    split_csv_list,
)

ANVISA_CSV_ENCODING = "iso-8859-1"
ANVISA_CSV_DELIMITER = ";"
REGULATORIO_FILENAME = "regulatorio.db"


@dataclass(frozen=True)
class RemoteCheckResult:
    """Resultado da checagem HTTP condicional (ETag / Last-Modified)."""

    status: str  # 'up_to_date', 'update_available', 'offline'
    etag: str | None = None
    last_modified: str | None = None
    message: str = ""


@dataclass(frozen=True)
class UpdateResult:
    """Resultado estruturado da atualização de regulatorio.db."""

    status: str  # 'up_to_date', 'updated', 'offline', 'schema_error', 'error'
    message: str
    inserted: int = 0
    updated: int = 0
    deactivated: int = 0
    unchanged: int = 0
    rejected: int = 0
    backup_path: Path | None = None
    data_label: str = ""

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["backup_path"] = str(self.backup_path.name) if self.backup_path else None
        return data


def _read_latest_fonte(db_path: Path) -> dict[str, str | None]:
    """Lê os metadados da fonte mais recente registrada em regulatorio.db."""
    if not db_path.exists():
        return {}
    conn = connect(db_path)
    try:
        row = conn.execute(
            """
            SELECT url, data_documento, data_coleta, etag, last_modified
            FROM fonte
            ORDER BY id DESC
            LIMIT 1;
            """
        ).fetchone()
        if row is None:
            return {}
        return {
            "url": row["url"],
            "data_documento": row["data_documento"],
            "data_coleta": row["data_coleta"],
            "etag": row["etag"],
            "last_modified": row["last_modified"],
        }
    except sqlite3.Error:
        return {}
    finally:
        conn.close()


def format_anvisa_date_label(date_str: str | None) -> str:
    """Formata data ISO ('YYYY-MM-DD[ HH:MM:SS]') como 'Dados da ANVISA de DD/MM/AAAA'."""
    cleaned = clean_text(date_str)
    if not cleaned:
        return "Dados da ANVISA: data não encontrada"
    date_part = cleaned.split(" ", 1)[0].split("T", 1)[0]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            dt = datetime.strptime(date_part, fmt)
            return f"Dados da ANVISA de {dt.strftime('%d/%m/%Y')}"
        except ValueError:
            continue
    return "Dados da ANVISA: data não encontrada"


def get_anvisa_data_label(db_path: Path) -> str:
    """Retorna rótulo pronto para exibição com a data dos dados ANVISA em regulatorio.db."""
    fonte = _read_latest_fonte(db_path)
    return format_anvisa_date_label(fonte.get("data_documento") or fonte.get("data_coleta"))


def backup_regulatorio_db(db_path: Path, backup_dir: Path | None = None) -> Path:
    """Cria backup seguro de regulatorio.db via SQLite online backup API."""
    db_path = Path(db_path)
    target_dir = Path(backup_dir) if backup_dir is not None else db_path.parent / "backups"
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    backup_path = target_dir / f"regulatorio_backup_{stamp}.db"

    src_conn = sqlite3.connect(str(db_path))
    dst_conn = sqlite3.connect(str(backup_path))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    return backup_path


def _is_bundled_newer(bundled_path: Path, user_copy_path: Path) -> bool:
    """Determina se o regulatorio.db empacotado em data/ é mais novo que a cópia do usuário."""
    bundled_fonte = _read_latest_fonte(bundled_path)
    user_fonte = _read_latest_fonte(user_copy_path)

    b_date = bundled_fonte.get("data_documento") or bundled_fonte.get("data_coleta") or ""
    u_date = user_fonte.get("data_documento") or user_fonte.get("data_coleta") or ""

    if b_date and u_date and b_date != u_date:
        return b_date > u_date
    if b_date and not u_date:
        return True
    return bundled_path.stat().st_mtime > user_copy_path.stat().st_mtime


def _atomic_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".db.tmp")
    shutil.copy2(src, tmp)
    tmp.replace(dst)


def ensure_user_regulatorio_db(
    bundled_db_path: Path | None = None,
    user_data_dir: Path | None = None,
) -> tuple[Path, str, Path | None]:
    """Garante cópia gravável de regulatorio.db na pasta de dados do usuário (Regra 18).

    Retorna (caminho_copia_usuario, acao, caminho_backup_ou_None), onde acao é:
    - 'copied': copiado de data/regulatorio.db na primeira abertura
    - 'replaced_newer_bundle': substituído por versão mais nova de data/ após backup
    - 'kept_user_copy': cópia existente mantida
    - 'initialized_empty': criado vazio quando data/regulatorio.db não existe
    """
    bundled = (
        Path(bundled_db_path)
        if bundled_db_path is not None
        else get_bundled_data_dir() / REGULATORIO_FILENAME
    )
    user_dir = get_user_data_dir(override_dir=user_data_dir)
    user_dir.mkdir(parents=True, exist_ok=True)
    user_copy = user_dir / REGULATORIO_FILENAME

    if not user_copy.exists():
        if bundled.exists():
            _atomic_copy(bundled, user_copy)
            init_database(user_copy, "regulatorio")
            return user_copy, "copied", None
        init_database(user_copy, "regulatorio")
        return user_copy, "initialized_empty", None

    if bundled.exists() and _is_bundled_newer(bundled, user_copy):
        backup_path = backup_regulatorio_db(user_copy)
        _atomic_copy(bundled, user_copy)
        init_database(user_copy, "regulatorio")
        return user_copy, "replaced_newer_bundle", backup_path

    init_database(user_copy, "regulatorio")
    return user_copy, "kept_user_copy", None


def check_anvisa_remote_update(
    db_path: Path,
    url: str = ANVISA_CSV_URL,
    timeout: float = 5.0,
    opener: Callable[..., object] | None = None,
) -> RemoteCheckResult:
    """Checa se há atualização remota via ETag/Last-Modified com falha silenciosa se offline."""
    fonte = _read_latest_fonte(db_path)
    stored_etag = fonte.get("etag")
    stored_lm = fonte.get("last_modified")

    headers = {"User-Agent": "Farmacobusque-Updater/1.0"}
    if stored_etag:
        headers["If-None-Match"] = stored_etag
    if stored_lm:
        headers["If-Modified-Since"] = stored_lm

    req = urllib.request.Request(url, headers=headers, method="HEAD")
    open_fn = opener or urllib.request.urlopen

    try:
        with open_fn(req, timeout=timeout) as resp:
            status_code = getattr(resp, "status", 200)
            resp_headers = getattr(resp, "headers", {})
            remote_etag = resp_headers.get("ETag")
            remote_lm = resp_headers.get("Last-Modified")

            if status_code == 304:
                return RemoteCheckResult(
                    status="up_to_date",
                    etag=stored_etag,
                    last_modified=stored_lm,
                    message="Base regulatória já está atualizada (HTTP 304).",
                )
            if stored_etag and remote_etag and stored_etag == remote_etag:
                return RemoteCheckResult(
                    status="up_to_date",
                    etag=remote_etag,
                    last_modified=remote_lm,
                    message="Base regulatória já está atualizada (ETag idêntico).",
                )
            if not stored_etag and stored_lm and remote_lm and stored_lm == remote_lm:
                return RemoteCheckResult(
                    status="up_to_date",
                    etag=remote_etag,
                    last_modified=remote_lm,
                    message="Base regulatória já está atualizada (Last-Modified idêntico).",
                )
            return RemoteCheckResult(
                status="update_available",
                etag=remote_etag,
                last_modified=remote_lm,
                message="Nova versão da base da ANVISA disponível.",
            )
    except urllib.error.HTTPError as exc:
        if exc.code == 304:
            return RemoteCheckResult(
                status="up_to_date",
                etag=stored_etag,
                last_modified=stored_lm,
                message="Base regulatória já está atualizada (HTTP 304).",
            )
        return RemoteCheckResult(
            status="offline",
            message=f"Não foi possível verificar atualizações (HTTP {exc.code}).",
        )
    except (urllib.error.URLError, TimeoutError, OSError):
        return RemoteCheckResult(
            status="offline",
            message="Sem conexão ou tempo esgotado ao verificar atualizações da ANVISA.",
        )


def _compute_file_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _parse_int(value: str | None) -> int | None:
    cleaned = clean_text(value)
    if not cleaned:
        return None
    try:
        return int(cleaned)
    except ValueError:
        return None


def _row_identity(co_seq_produto: int | None, numero_registro: str | None, nome_norm: str) -> str:
    if co_seq_produto is not None:
        return f"seq:{co_seq_produto}"
    if numero_registro:
        return f"reg:{numero_registro}"
    return f"nome:{nome_norm}"


def apply_anvisa_csv_update(
    db_path: Path,
    csv_path: Path,
    url: str = ANVISA_CSV_URL,
    etag: str | None = None,
    last_modified: str | None = None,
    encoding: str = ANVISA_CSV_ENCODING,
    backup_dir: Path | None = None,
) -> UpdateResult:
    """Valida CSV, faz backup automático e aplica diff incremental em regulatorio.db."""
    db_path = Path(db_path)
    csv_path = Path(csv_path)
    init_database(db_path, "regulatorio")

    # 1. Validação prévia do cabeçalho ANTES de backup ou qualquer escrita
    from src.pipeline.anvisa.importer import SchemaValidationError, validate_csv_columns

    try:
        with csv_path.open("r", encoding=encoding, newline="") as fh:
            reader = csv.DictReader(fh, delimiter=ANVISA_CSV_DELIMITER)
            validate_csv_columns(reader.fieldnames)
    except SchemaValidationError as exc:
        return UpdateResult(
            status="schema_error",
            message=f"Atualização abortada: {exc}. A base anterior foi mantida intacta.",
            data_label=get_anvisa_data_label(db_path),
        )

    # 2. Backup automático antes de aplicar mudanças
    backup_path = backup_regulatorio_db(db_path, backup_dir=backup_dir)
    file_sha256 = _compute_file_sha256(csv_path)
    now_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    inserted = 0
    updated = 0
    deactivated = 0
    unchanged = 0
    rejected = 0
    data_documento: str | None = None

    conn = connect(db_path)
    try:
        with conn:
            # Carrega caches de entidades existentes
            pa_cache: dict[str, int] = {
                row["nome_normalizado"]: row["id"]
                for row in conn.execute("SELECT id, nome_normalizado FROM principio_ativo;")
            }
            fab_cache: dict[str, int] = {}
            for row in conn.execute("SELECT id, cnpj, razao_social FROM fabricante;"):
                key = row["cnpj"] if row["cnpj"] else normalize_key(row["razao_social"])
                fab_cache[key] = row["id"]

            # Carrega produtos e registros existentes para diff
            existing_products: dict[str, dict[str, object]] = {}
            reg_by_prod: dict[int, sqlite3.Row] = {
                row["produto_id"]: row
                for row in conn.execute("SELECT * FROM registro;")
            }
            for prod in conn.execute("SELECT * FROM produto;"):
                reg = reg_by_prod.get(prod["id"])
                num_reg = reg["numero_registro"] if reg else None
                key = _row_identity(prod["co_seq_produto"], num_reg, prod["nome_normalizado"])
                existing_products[key] = {"produto": prod, "registro": reg}

            fonte_id = conn.execute(
                """
                INSERT INTO fonte (
                    nome, url, data_documento, data_coleta, etag, last_modified, hash_conteudo, observacoes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "ANVISA - TA_CONSULTA_MEDICAMENTOS.CSV (atualização incremental)",
                    url,
                    None,
                    now_date,
                    etag,
                    last_modified,
                    file_sha256,
                    "Atualização incremental em andamento",
                ),
            ).lastrowid

            seen_keys: set[str] = set()
            touched_for_relations: list[tuple[int, int | None, str, str]] = []

            with csv_path.open("r", encoding=encoding, newline="") as fh:
                reader = csv.DictReader(fh, delimiter=ANVISA_CSV_DELIMITER)
                for row in reader:
                    if None in row:
                        rejected += 1
                        continue
                    nome_produto = clean_text(row.get("NO_PRODUTO"))
                    numero_registro = clean_text(row.get("NU_REGISTRO_PRODUTO"))
                    numero_processo = clean_text(row.get("NU_PROCESSO"))
                    co_seq_prod = _parse_int(row.get("CO_SEQ_PRODUTO"))
                    co_seq_notif = clean_text(row.get("CO_SEQ_NOTIFICACAO"))

                    if not nome_produto or normalize_key(nome_produto) in (
                        "n?o declarado",
                        "nao declarado",
                    ):
                        rejected += 1
                        continue
                    if not any((numero_registro, numero_processo, co_seq_prod, co_seq_notif)):
                        rejected += 1
                        continue

                    cat_reg_raw = clean_text(row.get("DS_TIPO_CATEGORIA_REGULATORIA"))
                    subst_raw_check = clean_text(row.get("SUBSTANCIAS_MEDICAMENTOS"))
                    if normalize_key(cat_reg_raw) in (
                        "baixo risco",
                        "dinamizado",
                        "gases medicinais",
                    ) or not subst_raw_check:
                        rejected += 1
                        continue

                    if data_documento is None:
                        data_documento = parse_anvisa_date(row.get("DT_CARGA_ETL"))

                    nome_norm = normalize_key(nome_produto)
                    key = _row_identity(co_seq_prod, numero_registro, nome_norm)
                    seen_keys.add(key)

                    # Princípio ativo
                    subst_raw = clean_text(row.get("SUBSTANCIAS_MEDICAMENTOS"))
                    subst_list = split_csv_list(subst_raw)
                    codigo_atc = clean_text(row.get("CO_ATC"))
                    cod_subs = split_csv_list(row.get("CO_SUBSTANCIA"))
                    primary_pa_id: int | None = None
                    for idx, subst_nome in enumerate(subst_list):
                        skey = normalize_key(subst_nome)
                        pa_id = pa_cache.get(skey)
                        if pa_id is None:
                            csub = cod_subs[idx] if idx < len(cod_subs) else None
                            pa_id = conn.execute(
                                """
                                INSERT INTO principio_ativo
                                    (nome, nome_normalizado, codigo_substancia, codigo_atc, fonte_id)
                                VALUES (?, ?, ?, ?, ?)
                                """,
                                (subst_nome, skey, csub, codigo_atc, fonte_id),
                            ).lastrowid
                            pa_cache[skey] = pa_id
                        if idx == 0:
                            primary_pa_id = pa_id

                    # Fabricante
                    razao = clean_text(row.get("NO_RAZAO_SOCIAL_EMPRESA"))
                    cnpj = normalize_cnpj(row.get("NU_CNPJ_EMPRESA"))
                    fab_id: int | None = None
                    if razao or cnpj:
                        fkey = cnpj if cnpj else normalize_key(razao)
                        fab_id = fab_cache.get(fkey)
                        if fab_id is None:
                            fab_id = conn.execute(
                                "INSERT INTO fabricante (razao_social, cnpj, fonte_id) VALUES (?, ?, ?)",
                                (razao or "não encontrado", cnpj, fonte_id),
                            ).lastrowid
                            fab_cache[fkey] = fab_id

                    cat_reg = clean_text(row.get("DS_TIPO_CATEGORIA_REGULATORIA"))
                    ref_texto = clean_text(row.get("DS_REFERENCIA"))
                    tarja = clean_text(row.get("CO_TARJA"))
                    restricao = clean_text(row.get("CO_RESTRICAO"))
                    forma_fisica = clean_text(row.get("CO_FORMA_FISICA"))
                    situacao = clean_text(row.get("VALIDADE_SITUACAO"))
                    data_pub = parse_anvisa_date(row.get("DATA_PUBLICACAO"))
                    data_venc = parse_anvisa_date(row.get("DT_VENCIMENTO_PRODUTO"))
                    venc_mes_ano = clean_text(row.get("VENCIMENTO_MES_ANO"))
                    data_canc = parse_anvisa_date(row.get("DATA_CANCELAMENTO"))
                    tipo_aut = clean_text(row.get("TIPO_AUTORIZACAO"))
                    data_ult = parse_anvisa_date(row.get("DATA_ULTIMA_ATUALIZACAO"))

                    existing = existing_products.get(key)
                    if existing is None:
                        prod_id = conn.execute(
                            """
                            INSERT INTO produto (
                                co_seq_produto, nome_comercial, nome_normalizado, categoria_regulatoria,
                                principio_ativo_id, principio_ativo_texto, fabricante_id,
                                codigo_atc, tarja, restricao_uso, forma_fisica,
                                referencia_texto, url_bulario, data_bula, fonte_id
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                co_seq_prod,
                                nome_produto,
                                nome_norm,
                                cat_reg,
                                primary_pa_id,
                                subst_raw,
                                fab_id,
                                codigo_atc,
                                tarja,
                                restricao,
                                forma_fisica,
                                ref_texto,
                                BULARIO_BASE_URL,
                                None,
                                fonte_id,
                            ),
                        ).lastrowid

                        if numero_registro:
                            conn.execute(
                                """
                                INSERT INTO registro (
                                    produto_id, numero_registro, numero_processo, situacao,
                                    data_publicacao, data_vencimento, vencimento_mes_ano,
                                    data_cancelamento, tipo_autorizacao, data_ultima_atualizacao, fonte_id
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    prod_id,
                                    numero_registro,
                                    numero_processo,
                                    situacao,
                                    data_pub,
                                    data_venc,
                                    venc_mes_ano,
                                    data_canc,
                                    tipo_aut,
                                    data_ult,
                                    fonte_id,
                                ),
                            )

                        ap_ids = split_csv_list(row.get("CO_SEQ_APRESENTACAO_PRODUTO"))
                        comp = clean_text(row.get("COMPLEMENTO"))
                        if ap_ids or comp:
                            conn.execute(
                                """
                                INSERT INTO apresentacao (
                                    produto_id, co_seq_apresentacao, descricao, forma_fisica,
                                    situacao, dispensa_fracionada, tarja, fonte_id
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    prod_id,
                                    ", ".join(ap_ids) if ap_ids else None,
                                    comp or f"{len(ap_ids)} apresentação(ões) registrada(s) na ANVISA",
                                    forma_fisica,
                                    clean_text(row.get("TP_SITUACAO_APRESENTACAO")),
                                    clean_text(row.get("ST_DISPENSA_FRACIONADA")),
                                    tarja,
                                    fonte_id,
                                ),
                            )

                        tipo_rel = map_categoria_relacao(cat_reg)
                        if tipo_rel and ref_texto:
                            touched_for_relations.append((prod_id, primary_pa_id, tipo_rel, ref_texto))
                        inserted += 1
                    else:
                        old_prod: sqlite3.Row = existing["produto"]  # type: ignore[assignment]
                        old_reg: sqlite3.Row | None = existing["registro"]  # type: ignore[assignment]
                        prod_id = old_prod["id"]

                        prod_changed = (
                            old_prod["nome_comercial"] != nome_produto
                            or old_prod["categoria_regulatoria"] != cat_reg
                            or old_prod["principio_ativo_texto"] != subst_raw
                            or old_prod["codigo_atc"] != codigo_atc
                            or old_prod["tarja"] != tarja
                            or old_prod["restricao_uso"] != restricao
                            or old_prod["forma_fisica"] != forma_fisica
                            or old_prod["referencia_texto"] != ref_texto
                        )
                        reg_changed = False
                        if numero_registro:
                            if old_reg is None:
                                reg_changed = True
                            else:
                                reg_changed = (
                                    old_reg["numero_registro"] != numero_registro
                                    or old_reg["numero_processo"] != numero_processo
                                    or old_reg["situacao"] != situacao
                                    or old_reg["vencimento_mes_ano"] != venc_mes_ano
                                    or old_reg["data_cancelamento"] != data_canc
                                )

                        if prod_changed or reg_changed:
                            conn.execute(
                                """
                                UPDATE produto
                                SET nome_comercial = ?, nome_normalizado = ?, categoria_regulatoria = ?,
                                    principio_ativo_id = ?, principio_ativo_texto = ?, fabricante_id = ?,
                                    codigo_atc = ?, tarja = ?, restricao_uso = ?, forma_fisica = ?,
                                    referencia_texto = ?, fonte_id = ?
                                WHERE id = ?;
                                """,
                                (
                                    nome_produto,
                                    nome_norm,
                                    cat_reg,
                                    primary_pa_id,
                                    subst_raw,
                                    fab_id,
                                    codigo_atc,
                                    tarja,
                                    restricao,
                                    forma_fisica,
                                    ref_texto,
                                    fonte_id,
                                    prod_id,
                                ),
                            )
                            if numero_registro:
                                if old_reg is None:
                                    conn.execute(
                                        """
                                        INSERT INTO registro (
                                            produto_id, numero_registro, numero_processo, situacao,
                                            data_publicacao, data_vencimento, vencimento_mes_ano,
                                            data_cancelamento, tipo_autorizacao, data_ultima_atualizacao, fonte_id
                                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                        """,
                                        (
                                            prod_id,
                                            numero_registro,
                                            numero_processo,
                                            situacao,
                                            data_pub,
                                            data_venc,
                                            venc_mes_ano,
                                            data_canc,
                                            tipo_aut,
                                            data_ult,
                                            fonte_id,
                                        ),
                                    )
                                else:
                                    conn.execute(
                                        """
                                        UPDATE registro
                                        SET numero_registro = ?, numero_processo = ?, situacao = ?,
                                            data_publicacao = ?, data_vencimento = ?, vencimento_mes_ano = ?,
                                            data_cancelamento = ?, tipo_autorizacao = ?,
                                            data_ultima_atualizacao = ?, fonte_id = ?
                                        WHERE id = ?;
                                        """,
                                        (
                                            numero_registro,
                                            numero_processo,
                                            situacao,
                                            data_pub,
                                            data_venc,
                                            venc_mes_ano,
                                            data_canc,
                                            tipo_aut,
                                            data_ult,
                                            fonte_id,
                                            old_reg["id"],
                                        ),
                                    )
                            tipo_rel = map_categoria_relacao(cat_reg)
                            if tipo_rel and ref_texto:
                                conn.execute(
                                    "DELETE FROM relacao_produto WHERE produto_id = ? AND tipo IN ('generico', 'similar');",
                                    (prod_id,),
                                )
                                touched_for_relations.append((prod_id, primary_pa_id, tipo_rel, ref_texto))
                            updated += 1
                        else:
                            unchanged += 1

            # Produtos ausentes na nova carga: marcar como Inativo sem apagar registros
            for key, info in existing_products.items():
                if key in seen_keys:
                    continue
                old_reg = info["registro"]  # type: ignore[assignment]
                if old_reg is not None and (old_reg["situacao"] or "").lower() != "inativo":
                    conn.execute(
                        """
                        UPDATE registro
                        SET situacao = 'Inativo', data_ultima_atualizacao = ?, fonte_id = ?
                        WHERE id = ?;
                        """,
                        (now_date, fonte_id, old_reg["id"]),
                    )
                    deactivated += 1

            # Atualiza relações para produtos novos/alterados
            if touched_for_relations:
                _resolve_incremental_relations(conn, fonte_id, touched_for_relations)

            # Atualiza índice FTS5 se houve qualquer alteração
            if inserted or updated or deactivated:
                rebuild_fts_index(conn)

            obs = (
                f"Diff aplicado: inseridos={inserted}, atualizados={updated}, "
                f"inativados={deactivated}, inalterados={unchanged}, rejeitados={rejected}"
            )
            conn.execute(
                "UPDATE fonte SET data_documento = ?, observacoes = ? WHERE id = ?;",
                (data_documento or now_date, obs, fonte_id),
            )

        integrity = check_integrity(conn)
        fk_errors = check_foreign_keys(conn)
        if integrity != ["ok"] or fk_errors:
            conn.close()
            _atomic_copy(backup_path, db_path)
            return UpdateResult(
                status="error",
                message="Falha de integridade após atualização; backup restaurado.",
                backup_path=backup_path,
                data_label=get_anvisa_data_label(db_path),
            )
    finally:
        try:
            conn.close()
        except sqlite3.Error:
            pass

    return UpdateResult(
        status="updated",
        message=(
            f"Base regulatória atualizada: {inserted} novo(s), {updated} alterado(s), "
            f"{deactivated} inativado(s), {unchanged} inalterado(s)."
        ),
        inserted=inserted,
        updated=updated,
        deactivated=deactivated,
        unchanged=unchanged,
        rejected=rejected,
        backup_path=backup_path,
        data_label=get_anvisa_data_label(db_path),
    )


def _resolve_incremental_relations(
    conn: sqlite3.Connection,
    fonte_id: int,
    touched: list[tuple[int, int | None, str, str]],
) -> None:
    """Resolve relações de produtos inseridos/atualizados contra o catálogo atual."""
    by_name: dict[str, list[tuple[int, str, int | None, str]]] = {}
    for row in conn.execute(
        "SELECT id, nome_normalizado, categoria_regulatoria, principio_ativo_id, nome_comercial FROM produto;"
    ):
        by_name.setdefault(row["nome_normalizado"], []).append(
            (row["id"], normalize_key(row["categoria_regulatoria"]), row["principio_ativo_id"], row["nome_comercial"])
        )

    existing_refs = {
        row[0]
        for row in conn.execute("SELECT produto_id FROM relacao_produto WHERE tipo = 'referencia';")
    }

    for prod_id, pa_id, tipo_rel, ref_texto in touched:
        candidates = by_name.get(normalize_key(ref_texto), [])
        ref_id: int | None = None
        ref_nome: str = ref_texto
        if candidates:
            best = min(
                candidates,
                key=lambda c: (
                    0 if c[1] not in ("generico", "similar") else 1,
                    0 if (pa_id is not None and c[2] == pa_id) else 1,
                    c[0],
                ),
            )
            ref_id, ref_nome = best[0], best[3]

        intercamb = "confirmada" if tipo_rel == "generico" else "nao_confirmada"
        conn.execute(
            """
            INSERT INTO relacao_produto (
                produto_id, produto_referencia_id, referencia_nome_origem,
                tipo, intercambialidade, fonte_id
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (prod_id, ref_id, ref_texto, tipo_rel, intercamb, fonte_id),
        )
        if ref_id is not None and ref_id not in existing_refs:
            conn.execute(
                """
                INSERT INTO relacao_produto (
                    produto_id, produto_referencia_id, referencia_nome_origem,
                    tipo, intercambialidade, fonte_id
                ) VALUES (?, ?, ?, 'referencia', 'nao_confirmada', ?)
                """,
                (ref_id, ref_id, ref_nome, fonte_id),
            )
            existing_refs.add(ref_id)


def update_regulatorio_from_remote(
    db_path: Path,
    cache_dir: Path,
    url: str = ANVISA_CSV_URL,
    check_timeout: float = 5.0,
    download_timeout: float = 120.0,
    opener: Callable[..., object] | None = None,
) -> UpdateResult:
    """Serviço completo para a UI chamar: checa ETag/Last-Modified, baixa se novo e aplica diff."""
    check = check_anvisa_remote_update(
        db_path=db_path, url=url, timeout=check_timeout, opener=opener
    )
    if check.status in ("up_to_date", "offline"):
        return UpdateResult(
            status=check.status,
            message=check.message,
            data_label=get_anvisa_data_label(db_path),
        )

    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    csv_path = cache_dir / "TA_CONSULTA_MEDICAMENTOS.CSV"
    tmp_path = cache_dir / "TA_CONSULTA_MEDICAMENTOS.CSV.tmp"

    req = urllib.request.Request(url, headers={"User-Agent": "Farmacobusque-Updater/1.0"})
    open_fn = opener or urllib.request.urlopen
    try:
        with open_fn(req, timeout=download_timeout) as resp:
            resp_headers = getattr(resp, "headers", {})
            etag = resp_headers.get("ETag") or check.etag
            last_modified = resp_headers.get("Last-Modified") or check.last_modified
            with tmp_path.open("wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
        tmp_path.replace(csv_path)
    except (urllib.error.URLError, TimeoutError, OSError):
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        return UpdateResult(
            status="offline",
            message="Falha de rede durante o download da atualização da ANVISA.",
            data_label=get_anvisa_data_label(db_path),
        )

    return apply_anvisa_csv_update(
        db_path=db_path,
        csv_path=csv_path,
        url=url,
        etag=etag,
        last_modified=last_modified,
    )
