"""Testes automatizados 100% offline da atualização de regulatorio.db (Etapa 5)."""

from __future__ import annotations

import csv
import io
import sys
import urllib.error
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.db import (  # noqa: E402
    apply_anvisa_csv_update,
    check_anvisa_remote_update,
    check_foreign_keys,
    check_integrity,
    connect,
    ensure_user_databases,
    ensure_user_regulatorio_db,
    get_anvisa_data_label,
    update_regulatorio_from_remote,
)
from src.pipeline.anvisa import (  # noqa: E402
    ANVISA_CSV_URL,
    DownloadMetadata,
    import_anvisa_csv,
)

FIXTURE_CSV = Path(__file__).resolve().parent / "fixtures" / "anvisa_sample.csv"


class _FakeHTTPResponse:
    def __init__(self, body: bytes = b"", status: int = 200, headers: dict[str, str] | None = None):
        self._buf = io.BytesIO(body)
        self.status = status
        self.headers = headers or {}

    def read(self, size: int = -1) -> bytes:
        return self._buf.read(size)

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, *args: object) -> None:
        self._buf.close()


def _build_initial_db(tmp_path: Path, etag: str = '"etag-v1"', last_mod: str = "Wed, 23 Dec 2026 10:01:39 GMT") -> Path:
    db_path = tmp_path / "regulatorio.db"
    meta = DownloadMetadata(
        url=ANVISA_CSV_URL,
        data_coleta="2026-12-23",
        etag=etag,
        last_modified=last_mod,
        sha256="a" * 64,
        content_length=FIXTURE_CSV.stat().st_size,
    )
    import_anvisa_csv(csv_path=FIXTURE_CSV, db_path=db_path, metadata=meta)
    return db_path


def _load_fixture_rows() -> tuple[list[str], list[dict[str, str]]]:
    with FIXTURE_CSV.open("r", encoding="iso-8859-1", newline="") as fh:
        reader = csv.DictReader(fh, delimiter=";")
        assert reader.fieldnames is not None
        return list(reader.fieldnames), list(reader)


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="iso-8859-1", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def test_remote_check_up_to_date_304_and_offline_silent(tmp_path: Path) -> None:
    """(a) Arquivo igual (HTTP 304 / mesmo ETag) não altera banco; offline falha silenciosamente."""
    db_path = _build_initial_db(tmp_path)
    mtime_before = db_path.stat().st_mtime_ns

    # Simula HTTP 304 Not Modified
    def _opener_304(req, timeout=5.0):
        raise urllib.error.HTTPError(req.full_url, 304, "Not Modified", {}, None)

    res_304 = update_regulatorio_from_remote(
        db_path=db_path, cache_dir=tmp_path / "cache", opener=_opener_304
    )
    assert res_304.status == "up_to_date"
    assert db_path.stat().st_mtime_ns == mtime_before
    assert res_304.data_label == "Dados da ANVISA de 23/12/2026"

    # Simula ETag idêntico em HEAD 200
    def _opener_same_etag(req, timeout=5.0):
        return _FakeHTTPResponse(headers={"ETag": '"etag-v1"', "Last-Modified": "Wed, 23 Dec 2026 10:01:39 GMT"})

    check_same = check_anvisa_remote_update(db_path=db_path, opener=_opener_same_etag)
    assert check_same.status == "up_to_date"

    # Simula modo offline (URLError) -> falha silenciosa sem exceção
    def _opener_offline(req, timeout=5.0):
        raise urllib.error.URLError("sem rede")

    res_off = update_regulatorio_from_remote(
        db_path=db_path, cache_dir=tmp_path / "cache", opener=_opener_offline
    )
    assert res_off.status == "offline"
    assert db_path.stat().st_mtime_ns == mtime_before


def test_incremental_diff_insert_update_deactivate_and_user_dbs_untouched(tmp_path: Path) -> None:
    """(b)+(e) Diff com 1 alterada, 1 nova e 1 removida; backup; user DBs intactos; integrity/FK ok."""
    user_dir = tmp_path / "user_data"
    user_dbs = ensure_user_databases(override_dir=user_dir)
    # Grava um registro de usuário em notas.db para provar que nunca é tocado
    with connect(user_dbs["notas"]) as nconn:
        nconn.execute(
            "INSERT INTO nota (tipo_registro, registro_id, titulo, conteudo, criado_em, atualizado_em) "
            "VALUES ('geral', 1, '[FICTÍCIO] Minha nota', '[FICTÍCIO] Conteúdo preservado', '2026-12-23', '2026-12-23')"
        )
    notas_mtime_before = user_dbs["notas"].stat().st_mtime_ns

    db_path = _build_initial_db(user_dir)
    with connect(db_path) as conn:
        produtos_antes = conn.execute("SELECT COUNT(*) FROM produto;").fetchone()[0]

    fieldnames, rows = _load_fixture_rows()
    # Escolhe 1 linha ativa para remover e 1 linha válida para alterar
    active_indices = [
        i
        for i, r in enumerate(rows)
        if (r.get("VALIDADE_SITUACAO") or "").strip().lower() == "ativo"
        and (r.get("NU_REGISTRO_PRODUTO") or "").strip()
        and (r.get("NO_PRODUTO") or "").strip().upper() != "N?O DECLARADO"
    ]
    assert len(active_indices) >= 2
    idx_remove = active_indices[0]
    idx_alter = active_indices[1]

    removed_reg = rows[idx_remove]["NU_REGISTRO_PRODUTO"].strip()
    altered_reg = rows[idx_alter]["NU_REGISTRO_PRODUTO"].strip()

    # Monta nova lista: altera 1 linha, remove 1 linha e adiciona 1 linha nova [FICTÍCIO]
    new_rows = []
    for i, r in enumerate(rows):
        if i == idx_remove:
            continue
        copy_r = dict(r)
        copy_r["DT_CARGA_ETL"] = "24/12/2026 07:01:48"
        if i == idx_alter:
            copy_r["CO_TARJA"] = "TARJA_ALTERADA_TESTE"
        new_rows.append(copy_r)

    nova_linha = dict(rows[idx_alter])
    nova_linha["CO_SEQ_PRODUTO"] = "999999999"
    nova_linha["NU_REGISTRO_PRODUTO"] = "999999999"
    nova_linha["NU_PROCESSO"] = "25351999999999999"
    nova_linha["NO_PRODUTO"] = "[FICTÍCIO] NOVO MEDICAMENTO ETAPA 5"
    nova_linha["DS_TIPO_CATEGORIA_REGULATORIA"] = "Similar"
    nova_linha["DS_REFERENCIA"] = "FOSAMAX"
    nova_linha["VALIDADE_SITUACAO"] = "Ativo"
    nova_linha["DT_CARGA_ETL"] = "24/12/2026 07:01:48"
    new_rows.append(nova_linha)

    updated_csv = tmp_path / "anvisa_v2.csv"
    _write_csv(updated_csv, fieldnames, new_rows)

    result = apply_anvisa_csv_update(
        db_path=db_path,
        csv_path=updated_csv,
        etag='"etag-v2"',
        last_modified="Thu, 24 Dec 2026 10:01:39 GMT",
    )

    assert result.status == "updated"
    assert result.inserted == 1
    assert result.updated == 1
    assert result.deactivated == 1
    assert result.backup_path is not None and result.backup_path.exists()
    assert result.data_label == "Dados da ANVISA de 24/12/2026"
    assert get_anvisa_data_label(db_path) == "Dados da ANVISA de 24/12/2026"

    conn = connect(db_path)
    try:
        assert check_integrity(conn) == ["ok"]
        assert check_foreign_keys(conn) == []

        # Nenhum produto apagado: total cresceu exatamente em +1
        produtos_depois = conn.execute("SELECT COUNT(*) FROM produto;").fetchone()[0]
        assert produtos_depois == produtos_antes + 1

        # Linha removida foi marcada como Inativo (não apagada)
        sit_removida = conn.execute(
            "SELECT situacao FROM registro WHERE numero_registro = ?;", (removed_reg,)
        ).fetchone()["situacao"]
        assert sit_removida == "Inativo"

        # Linha alterada foi atualizada
        tarja_alterada = conn.execute(
            """
            SELECT p.tarja FROM produto p
            JOIN registro r ON r.produto_id = p.id
            WHERE r.numero_registro = ?;
            """,
            (altered_reg,),
        ).fetchone()["tarja"]
        assert tarja_alterada == "TARJA_ALTERADA_TESTE"

        # Linha nova inserida com similar = nao_confirmada
        sim_inter = conn.execute(
            """
            SELECT rp.intercambialidade FROM relacao_produto rp
            JOIN produto p ON p.id = rp.produto_id
            WHERE p.co_seq_produto = 999999999;
            """
        ).fetchone()["intercambialidade"]
        assert sim_inter == "nao_confirmada"
    finally:
        conn.close()

    # Bancos do usuário intocados
    assert user_dbs["notas"].stat().st_mtime_ns == notas_mtime_before


def test_renamed_column_aborts_and_preserves_old_db(tmp_path: Path) -> None:
    """(c) CSV com coluna renomeada aborta antes de escrever e mantém base antiga intacta."""
    db_path = _build_initial_db(tmp_path)
    bytes_before = db_path.read_bytes()

    fieldnames, rows = _load_fixture_rows()
    renamed_fields = ["NO_PRODUTO_RENOMEADO" if f == "NO_PRODUTO" else f for f in fieldnames]
    bad_rows = []
    for r in rows[:5]:
        nr = {("NO_PRODUTO_RENOMEADO" if k == "NO_PRODUTO" else k): v for k, v in r.items()}
        bad_rows.append(nr)

    bad_csv = tmp_path / "anvisa_coluna_renomeada.csv"
    _write_csv(bad_csv, renamed_fields, bad_rows)

    res = apply_anvisa_csv_update(db_path=db_path, csv_path=bad_csv, etag='"etag-bad"')
    assert res.status == "schema_error"
    assert "NO_PRODUTO" in res.message
    assert res.backup_path is None
    assert db_path.read_bytes() == bytes_before


def test_ensure_user_regulatorio_copy_and_newer_bundle_replacement(tmp_path: Path) -> None:
    """(d) Copia data/regulatorio.db na 1ª abertura e substitui após backup se empacotado for mais novo."""
    data_dir = tmp_path / "data"
    user_dir = tmp_path / "user_data"
    data_dir.mkdir()

    bundled_db = _build_initial_db(data_dir, etag='"etag-v1"')

    # 1ª abertura: copia para a pasta do usuário
    user_copy, action1, backup1 = ensure_user_regulatorio_db(
        bundled_db_path=bundled_db, user_data_dir=user_dir
    )
    assert action1 == "copied"
    assert backup1 is None
    assert user_copy == user_dir / "regulatorio.db"
    assert user_copy.exists()

    # 2ª abertura com mesma versão: mantém cópia do usuário
    _, action2, backup2 = ensure_user_regulatorio_db(
        bundled_db_path=bundled_db, user_data_dir=user_dir
    )
    assert action2 == "kept_user_copy"
    assert backup2 is None

    # Simula novo pacote em data/ com data_documento mais recente
    with connect(bundled_db) as conn:
        conn.execute("UPDATE fonte SET data_documento = '2027-01-15 07:00:00';")

    _, action3, backup3 = ensure_user_regulatorio_db(
        bundled_db_path=bundled_db, user_data_dir=user_dir
    )
    assert action3 == "replaced_newer_bundle"
    assert backup3 is not None and backup3.exists()
    assert get_anvisa_data_label(user_copy) == "Dados da ANVISA de 15/01/2027"

    conn = connect(user_copy)
    try:
        assert check_integrity(conn) == ["ok"]
        assert check_foreign_keys(conn) == []
    finally:
        conn.close()
