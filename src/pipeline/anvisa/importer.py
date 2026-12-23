"""Importador do CSV oficial da ANVISA (TA_CONSULTA_MEDICAMENTOS.CSV) para regulatorio.db."""

from __future__ import annotations

import csv
import re
import sqlite3
import urllib.parse
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from src.db.connection import connect
from src.db.fts import rebuild_fts_index
from src.db.migrations import init_database
from src.pipeline.anvisa.download import (
    ANVISA_CSV_URL,
    BULARIO_BASE_URL,
    DownloadMetadata,
    load_or_build_metadata,
)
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

EXCLUDED_CATEGORIES: frozenset[str] = frozenset(
    {
        "baixo risco",
        "dinamizado",
        "gases medicinais",
    }
)

_CONC_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:MG/ML|MCG/ML|UI/ML|MG/G|MCG/G|G/ML|MG/DOSE|MCG/DOSE|MG|MCG|UG|G|UI|%|ML)\b",
    re.IGNORECASE,
)


def _extract_concentrations_from_text(text: str | None) -> list[str]:
    cleaned = clean_text(text)
    if not cleaned:
        return []
    found: list[str] = []
    seen: set[str] = set()
    for m in _CONC_RE.findall(cleaned):
        norm = re.sub(r"\s+", " ", m).strip().lower()
        if norm not in seen:
            seen.add(norm)
            found.append(norm)
    return found


def _load_enrichment_maps(
    csv_path: Path,
    restricao_csv_path: Path | None = None,
    precos_csv_path: Path | None = None,
) -> tuple[dict[str, dict[str, set[str]]], dict[str, dict[str, set[str]]], dict[str, str]]:
    """Carrega mapas auxiliares de TA_RESTRICAO_MEDICAMENTO.csv e TA_PRECOS_MEDICAMENTOS.csv."""
    restr_map: dict[str, dict[str, set[str]]] = {}
    precos_by_reg: dict[str, dict[str, set[str]]] = {}
    cas_by_subst: dict[str, str] = {}

    r_path = restricao_csv_path or (csv_path.parent / "TA_RESTRICAO_MEDICAMENTO.csv")
    if r_path.exists():
        with r_path.open("r", encoding=ANVISA_CSV_ENCODING, newline="") as fh:
            reader = csv.DictReader(fh, delimiter=ANVISA_CSV_DELIMITER)
            for row in reader:
                prod_key = normalize_key(row.get("NO_PRODUTO"))
                if not prod_key:
                    continue
                bucket = restr_map.setdefault(
                    prod_key,
                    {
                        "formas": set(),
                        "concentracoes": set(),
                        "categorias": set(),
                        "restricao_uso": set(),
                        "restricao_prescricao": set(),
                        "restrito_hospital": set(),
                    },
                )
                forma = clean_text(row.get("DS_FORMA_FISICA"))
                if forma:
                    bucket["formas"].add(forma)
                cat_prod = clean_text(row.get("DS_CATEGORIA_PRODUTO"))
                if cat_prod:
                    bucket["categorias"].add(cat_prod)
                ruso = clean_text(row.get("DS_RESTRICAO_USO"))
                if ruso:
                    bucket["restricao_uso"].add(ruso)
                rpresc = clean_text(row.get("DS_RESTRICAO_PRESCRICAO"))
                if rpresc:
                    bucket["restricao_prescricao"].add(rpresc)
                rhosp = clean_text(row.get("ST_RESTRITO_HOSPITAL"))
                if rhosp:
                    bucket["restrito_hospital"].add(rhosp)

    p_path = precos_csv_path or (csv_path.parent / "TA_PRECOS_MEDICAMENTOS.csv")
    if p_path.exists():
        with p_path.open("r", encoding=ANVISA_CSV_ENCODING, newline="") as fh:
            reader = csv.DictReader(fh, delimiter=ANVISA_CSV_DELIMITER)
            for row in reader:
                reg_raw = clean_text(row.get("NU_REGISTRO"))
                ap_desc = clean_text(row.get("DS_APRESENTACAO"))
                subst_key = normalize_key(row.get("DS_SUBSTANCIA"))
                cas = clean_text(row.get("DS_CAS"))
                if subst_key and cas and cas != "99999-99-9" and subst_key not in cas_by_subst:
                    cas_by_subst[subst_key] = cas
                if not reg_raw or not ap_desc:
                    continue
                reg9 = re.sub(r"\D+", "", reg_raw)[:9]
                if not reg9:
                    continue
                bucket = precos_by_reg.setdefault(
                    reg9, {"apresentacoes": set(), "concentracoes": set()}
                )
                if len(bucket["apresentacoes"]) < 12:
                    bucket["apresentacoes"].add(ap_desc)
                for c in _extract_concentrations_from_text(ap_desc):
                    bucket["concentracoes"].add(c)

    return restr_map, precos_by_reg, cas_by_subst

REQUIRED_COLUMNS: tuple[str, ...] = (
    "NU_PROCESSO",
    "NO_RAZAO_SOCIAL_EMPRESA",
    "VENCIMENTO_MES_ANO",
    "NU_CNPJ_EMPRESA",
    "NO_PRODUTO",
    "NU_REGISTRO_PRODUTO",
    "CO_SEQ_PRODUTO",
    "DATA_PUBLICACAO",
    "DS_TIPO_CATEGORIA_REGULATORIA",
    "DS_REFERENCIA",
    "TIPO_AUTORIZACAO",
    "SINONIMOS",
    "TP_SITUACAO_APRESENTACAO",
    "DATA_CANCELAMENTO",
    "CO_ATC",
    "CO_SUBSTANCIA",
    "CO_FORMA_FISICA",
    "CO_RESTRICAO",
    "CO_TARJA",
    "CO_SEQ_APRESENTACAO_PRODUTO",
    "ST_DISPENSA_FRACIONADA",
    "COMPLEMENTO",
    "SUBSTANCIAS_MEDICAMENTOS",
    "VALIDADE_SITUACAO",
    "DATA_ULTIMA_ATUALIZACAO",
    "DT_CARGA_ETL",
)


class SchemaValidationError(ValueError):
    """Erro levantado quando o CSV da ANVISA não possui as colunas esperadas."""


@dataclass(frozen=True)
class RejectedRow:
    """Registro de uma linha rejeitada/inconsistente durante a importação."""

    line_number: int
    reason: str
    produto: str | None = None
    numero_registro: str | None = None


@dataclass
class ImportReport:
    """Relatório estruturado do resultado da importação ANVISA."""

    source_url: str
    data_documento: str | None
    data_coleta: str
    etag: str | None
    last_modified: str | None
    rows_read: int = 0
    rows_imported: int = 0
    rows_rejected: int = 0
    rejection_reasons: dict[str, int] = field(default_factory=dict)
    rejected_samples: list[RejectedRow] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    relacoes_breakdown: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["rejected_samples"] = [asdict(r) for r in self.rejected_samples]
        return data

    def format_summary(self) -> str:
        lines = [
            f"Fonte: {self.source_url}",
            f"Data do documento: {self.data_documento or 'não encontrado'} | Coleta: {self.data_coleta}",
            f"ETag: {self.etag or 'não encontrado'} | Last-Modified: {self.last_modified or 'não encontrado'}",
            f"Linhas lidas: {self.rows_read} | Importadas: {self.rows_imported} | Rejeitadas: {self.rows_rejected}",
            "Registros gravados por tabela:",
        ]
        for table, count in self.counts.items():
            lines.append(f"  - {table}: {count}")
        lines.append("Relações (relacao_produto):")
        for key, count in self.relacoes_breakdown.items():
            lines.append(f"  - {key}: {count}")
        if self.rejection_reasons:
            lines.append("Motivos de rejeição:")
            for reason, count in sorted(self.rejection_reasons.items()):
                lines.append(f"  - {reason}: {count}")
        return "\n".join(lines)


def validate_csv_columns(fieldnames: list[str] | None) -> None:
    """Valida se o cabeçalho do CSV contém todas as colunas obrigatórias."""
    if not fieldnames:
        raise SchemaValidationError("CSV sem cabeçalho ou vazio.")
    present = {name.strip() for name in fieldnames if name}
    missing = [col for col in REQUIRED_COLUMNS if col not in present]
    if missing:
        raise SchemaValidationError(
            f"Colunas obrigatórias ausentes no CSV da ANVISA: {', '.join(missing)}"
        )


def _clear_regulatorio_tables(conn: sqlite3.Connection) -> None:
    """Limpa tabelas de dados regulatórios antes de uma carga limpa."""
    for table in (
        "relacao_produto",
        "apresentacao",
        "registro",
        "produto",
        "sinonimo",
        "fabricante",
        "principio_ativo",
        "fonte",
    ):
        conn.execute(f"DELETE FROM {table};")


def _parse_int(value: str | None) -> int | None:
    cleaned = clean_text(value)
    if not cleaned:
        return None
    try:
        return int(cleaned)
    except ValueError:
        return None


def import_anvisa_csv(
    csv_path: Path,
    db_path: Path,
    metadata: DownloadMetadata | None = None,
    limit: int | None = None,
    max_rejected_samples: int = 50,
    encoding: str = ANVISA_CSV_ENCODING,
    restricao_csv_path: Path | None = None,
    precos_csv_path: Path | None = None,
) -> ImportReport:
    """Importa TA_CONSULTA_MEDICAMENTOS.CSV para regulatorio.db de forma transacional."""
    csv_path = Path(csv_path)
    db_path = Path(db_path)
    meta = metadata or load_or_build_metadata(csv_path, url=ANVISA_CSV_URL)
    restr_map, precos_by_reg, cas_by_subst = _load_enrichment_maps(
        csv_path, restricao_csv_path=restricao_csv_path, precos_csv_path=precos_csv_path
    )

    init_database(db_path, "regulatorio")

    rejection_counter: Counter[str] = Counter()
    rejected_samples: list[RejectedRow] = []
    rows_read = 0
    rows_imported = 0
    data_documento: str | None = None

    # Estruturas em memória para deduplicação e resolução de relações
    pa_cache: dict[str, int] = {}
    sinonimo_seen: set[tuple[int, str]] = set()
    fab_cache: dict[str, int] = {}
    pending_relations: list[tuple[int, int | None, str, str]] = []
    # produto_info: (produto_id, nome_norm, categoria_norm, pa_id, situacao_norm, nome_original)
    produto_catalog: list[tuple[int, str, str, int | None, str, str]] = []

    with csv_path.open("r", encoding=encoding, newline="") as fh:
        reader = csv.DictReader(fh, delimiter=ANVISA_CSV_DELIMITER)
        validate_csv_columns(reader.fieldnames)

        conn = connect(db_path)
        try:
            with conn:
                _clear_regulatorio_tables(conn)
                fonte_id = conn.execute(
                    """
                    INSERT INTO fonte (
                        nome, url, data_documento, data_coleta, etag, last_modified, hash_conteudo, observacoes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "ANVISA - TA_CONSULTA_MEDICAMENTOS.CSV",
                        meta.url,
                        None,
                        meta.data_coleta,
                        meta.etag,
                        meta.last_modified,
                        meta.sha256,
                        f"Carga via pipeline ANVISA (limite={limit if limit is not None else 'completo'})",
                    ),
                ).lastrowid

                for line_number, row in enumerate(reader, start=2):
                    if limit is not None and rows_read >= limit:
                        break
                    rows_read += 1

                    # Verifica inconsistência estrutural de colunas extras/faltantes
                    if None in row:
                        reason = "colunas_inconsistentes"
                        rejection_counter[reason] += 1
                        if len(rejected_samples) < max_rejected_samples:
                            rejected_samples.append(
                                RejectedRow(
                                    line_number=line_number,
                                    reason=reason,
                                    produto=clean_text(row.get("NO_PRODUTO")),
                                    numero_registro=clean_text(row.get("NU_REGISTRO_PRODUTO")),
                                )
                            )
                        continue

                    nome_produto = clean_text(row.get("NO_PRODUTO"))
                    numero_registro = clean_text(row.get("NU_REGISTRO_PRODUTO"))
                    numero_processo = clean_text(row.get("NU_PROCESSO"))
                    co_seq_prod_raw = clean_text(row.get("CO_SEQ_PRODUTO"))
                    co_seq_notif_raw = clean_text(row.get("CO_SEQ_NOTIFICACAO"))

                    if not nome_produto:
                        reason = "nome_produto_vazio"
                        rejection_counter[reason] += 1
                        if len(rejected_samples) < max_rejected_samples:
                            rejected_samples.append(
                                RejectedRow(
                                    line_number=line_number,
                                    reason=reason,
                                    produto=None,
                                    numero_registro=numero_registro,
                                )
                            )
                        continue

                    if normalize_key(nome_produto) in ("n?o declarado", "nao declarado"):
                        reason = "nome_produto_nao_declarado"
                        rejection_counter[reason] += 1
                        if len(rejected_samples) < max_rejected_samples:
                            rejected_samples.append(
                                RejectedRow(
                                    line_number=line_number,
                                    reason=reason,
                                    produto=nome_produto,
                                    numero_registro=numero_registro,
                                )
                            )
                        continue

                    if not any((numero_registro, numero_processo, co_seq_prod_raw, co_seq_notif_raw)):
                        reason = "sem_identificador_regulatorio"
                        rejection_counter[reason] += 1
                        if len(rejected_samples) < max_rejected_samples:
                            rejected_samples.append(
                                RejectedRow(
                                    line_number=line_number,
                                    reason=reason,
                                    produto=nome_produto,
                                    numero_registro=None,
                                )
                            )
                        continue

                    categoria_reg = clean_text(row.get("DS_TIPO_CATEGORIA_REGULATORIA"))
                    cat_norm = normalize_key(categoria_reg)
                    substancias_raw = clean_text(row.get("SUBSTANCIAS_MEDICAMENTOS"))
                    tipo_aut_raw = clean_text(row.get("TIPO_AUTORIZACAO"))

                    if cat_norm in EXCLUDED_CATEGORIES or (
                        normalize_key(tipo_aut_raw) == "notificado" and not substancias_raw
                    ):
                        reason = "categoria_nao_medicamento"
                        rejection_counter[reason] += 1
                        if len(rejected_samples) < max_rejected_samples:
                            rejected_samples.append(
                                RejectedRow(
                                    line_number=line_number,
                                    reason=reason,
                                    produto=nome_produto,
                                    numero_registro=numero_registro,
                                )
                            )
                        continue

                    if not substancias_raw:
                        reason = "sem_principio_ativo"
                        rejection_counter[reason] += 1
                        if len(rejected_samples) < max_rejected_samples:
                            rejected_samples.append(
                                RejectedRow(
                                    line_number=line_number,
                                    reason=reason,
                                    produto=nome_produto,
                                    numero_registro=numero_registro,
                                )
                            )
                        continue

                    if data_documento is None:
                        dt_etl = parse_anvisa_date(row.get("DT_CARGA_ETL"))
                        if dt_etl:
                            data_documento = dt_etl

                    # 1. Princípio ativo e sinônimos
                    substancias = split_csv_list(substancias_raw)
                    codigo_atc = clean_text(row.get("CO_ATC"))
                    codigos_subst = split_csv_list(row.get("CO_SUBSTANCIA"))
                    primary_pa_id: int | None = None

                    for idx, subst_nome in enumerate(substancias):
                        subst_key = normalize_key(subst_nome)
                        pa_id = pa_cache.get(subst_key)
                        if pa_id is None:
                            cod_sub = codigos_subst[idx] if idx < len(codigos_subst) else None
                            cod_cas = cas_by_subst.get(subst_key)
                            pa_id = conn.execute(
                                """
                                INSERT INTO principio_ativo (
                                    nome, nome_normalizado, codigo_substancia, codigo_cas, codigo_atc, fonte_id
                                ) VALUES (?, ?, ?, ?, ?, ?)
                                """,
                                (subst_nome, subst_key, cod_sub, cod_cas, codigo_atc, fonte_id),
                            ).lastrowid
                            pa_cache[subst_key] = pa_id
                        if idx == 0:
                            primary_pa_id = pa_id

                    if primary_pa_id is not None:
                        for sin_termo in split_csv_list(row.get("SINONIMOS")):
                            sin_key = normalize_key(sin_termo)
                            if (primary_pa_id, sin_key) not in sinonimo_seen:
                                conn.execute(
                                    """
                                    INSERT INTO sinonimo (
                                        principio_ativo_id, termo, termo_normalizado, fonte_id
                                    ) VALUES (?, ?, ?, ?)
                                    """,
                                    (primary_pa_id, sin_termo, sin_key, fonte_id),
                                )
                                sinonimo_seen.add((primary_pa_id, sin_key))

                    # 2. Fabricante
                    razao_social = clean_text(row.get("NO_RAZAO_SOCIAL_EMPRESA"))
                    cnpj = normalize_cnpj(row.get("NU_CNPJ_EMPRESA"))
                    fab_id: int | None = None
                    if razao_social or cnpj:
                        fab_key = cnpj if cnpj else normalize_key(razao_social)
                        fab_id = fab_cache.get(fab_key)
                        if fab_id is None:
                            fab_id = conn.execute(
                                """
                                INSERT INTO fabricante (razao_social, cnpj, fonte_id)
                                VALUES (?, ?, ?)
                                """,
                                (razao_social or "não encontrado", cnpj, fonte_id),
                            ).lastrowid
                            fab_cache[fab_key] = fab_id

                    # 3. Produto (enriquecido com TA_RESTRICAO_MEDICAMENTO e TA_PRECOS_MEDICAMENTOS)
                    nome_norm = normalize_key(nome_produto)
                    referencia_texto = clean_text(row.get("DS_REFERENCIA"))
                    co_seq_produto = _parse_int(row.get("CO_SEQ_PRODUTO"))
                    tarja = clean_text(row.get("CO_TARJA"))
                    restr_info = restr_map.get(nome_norm)
                    restricao_uso = (
                        ", ".join(sorted(restr_info["restricao_uso"]))
                        if restr_info and restr_info["restricao_uso"]
                        else clean_text(row.get("CO_RESTRICAO"))
                    )
                    restricao_prescricao = (
                        ", ".join(sorted(restr_info["restricao_prescricao"]))
                        if restr_info and restr_info["restricao_prescricao"]
                        else None
                    )
                    restrito_hospital = (
                        ", ".join(sorted(restr_info["restrito_hospital"]))
                        if restr_info and restr_info["restrito_hospital"]
                        else None
                    )
                    forma_fisica = (
                        ", ".join(sorted(restr_info["formas"]))
                        if restr_info and restr_info["formas"]
                        else clean_text(row.get("CO_FORMA_FISICA"))
                    )
                    classe_terapeutica = (
                        ", ".join(sorted(restr_info["categorias"]))
                        if restr_info and restr_info["categorias"]
                        else None
                    )
                    situacao = clean_text(row.get("VALIDADE_SITUACAO"))
                    url_bulario = f"{BULARIO_BASE_URL}?nomeProduto={urllib.parse.quote(nome_produto)}"

                    produto_id = conn.execute(
                        """
                        INSERT INTO produto (
                            co_seq_produto, nome_comercial, nome_normalizado, categoria_regulatoria,
                            principio_ativo_id, principio_ativo_texto, fabricante_id, classe_terapeutica,
                            codigo_atc, tarja, restricao_uso, restricao_prescricao, restrito_hospital,
                            forma_fisica, referencia_texto, url_bulario, data_bula, fonte_id
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            co_seq_produto,
                            nome_produto,
                            nome_norm,
                            categoria_reg,
                            primary_pa_id,
                            substancias_raw,
                            fab_id,
                            classe_terapeutica,
                            codigo_atc,
                            tarja,
                            restricao_uso,
                            restricao_prescricao,
                            restrito_hospital,
                            forma_fisica,
                            referencia_texto,
                            url_bulario,
                            None,
                            fonte_id,
                        ),
                    ).lastrowid

                    produto_catalog.append(
                        (
                            produto_id,
                            nome_norm,
                            normalize_key(categoria_reg),
                            primary_pa_id,
                            normalize_key(situacao),
                            nome_produto,
                        )
                    )

                    # 4. Registro (grava quando houver numero_registro)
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
                                produto_id,
                                numero_registro,
                                numero_processo,
                                situacao,
                                parse_anvisa_date(row.get("DATA_PUBLICACAO")),
                                parse_anvisa_date(row.get("DT_VENCIMENTO_PRODUTO")),
                                clean_text(row.get("VENCIMENTO_MES_ANO")),
                                parse_anvisa_date(row.get("DATA_CANCELAMENTO")),
                                clean_text(row.get("TIPO_AUTORIZACAO")),
                                parse_anvisa_date(row.get("DATA_ULTIMA_ATUALIZACAO")),
                                fonte_id,
                            ),
                        )

                    # 5. Apresentação consolidada enriquecida com concentrações e apresentações reais
                    apresentacao_ids = split_csv_list(row.get("CO_SEQ_APRESENTACAO_PRODUTO"))
                    complemento = clean_text(row.get("COMPLEMENTO"))
                    sit_ap = clean_text(row.get("TP_SITUACAO_APRESENTACAO"))
                    disp_frac = clean_text(row.get("ST_DISPENSA_FRACIONADA"))
                    reg9 = re.sub(r"\D+", "", numero_registro)[:9] if numero_registro else ""
                    preco_info = precos_by_reg.get(reg9) if reg9 else None

                    conc_set: set[str] = set()
                    if preco_info and preco_info["concentracoes"]:
                        conc_set.update(preco_info["concentracoes"])
                    if restr_info and restr_info["concentracoes"]:
                        conc_set.update(restr_info["concentracoes"])
                    conc_str = ", ".join(sorted(conc_set)[:12]) if conc_set else None

                    if preco_info and preco_info["apresentacoes"]:
                        for ap_text in sorted(preco_info["apresentacoes"])[:8]:
                            conn.execute(
                                """
                                INSERT INTO apresentacao (
                                    produto_id, co_seq_apresentacao, descricao, concentracao,
                                    forma_fisica, situacao, dispensa_fracionada, tarja, fonte_id
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    produto_id,
                                    None,
                                    ap_text,
                                    conc_str,
                                    forma_fisica,
                                    sit_ap,
                                    disp_frac,
                                    tarja,
                                    fonte_id,
                                ),
                            )
                    elif apresentacao_ids or complemento or conc_str:
                        ap_codes_str = ", ".join(apresentacao_ids) if apresentacao_ids else None
                        desc = complemento or (
                            f"{len(apresentacao_ids)} apresentação(ões) registrada(s) na ANVISA"
                            if apresentacao_ids
                            else "Apresentação registrada na ANVISA"
                        )
                        conn.execute(
                            """
                            INSERT INTO apresentacao (
                                produto_id, co_seq_apresentacao, descricao, concentracao,
                                forma_fisica, situacao, dispensa_fracionada, tarja, fonte_id
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                produto_id,
                                ap_codes_str,
                                desc,
                                conc_str,
                                forma_fisica,
                                sit_ap,
                                disp_frac,
                                tarja,
                                fonte_id,
                            ),
                        )

                    # 6. Agenda criação de relação produto (somente quando fonte indica DS_REFERENCIA + categoria)
                    tipo_rel = map_categoria_relacao(categoria_reg)
                    if tipo_rel and referencia_texto:
                        pending_relations.append(
                            (produto_id, primary_pa_id, tipo_rel, referencia_texto)
                        )

                    rows_imported += 1

                # Atualiza data_documento na tabela fonte
                if data_documento:
                    conn.execute(
                        "UPDATE fonte SET data_documento = ? WHERE id = ?;",
                        (data_documento, fonte_id),
                    )

                # Segunda passada: resolver relações referência/genérico/similar
                relacoes_breakdown = _insert_relations(
                    conn=conn,
                    fonte_id=fonte_id,
                    produto_catalog=produto_catalog,
                    pending_relations=pending_relations,
                )

                # Reconstrói índice FTS5 automaticamente após importação
                rebuild_fts_index(conn)

                counts = {
                    table: conn.execute(f"SELECT COUNT(*) FROM {table};").fetchone()[0]
                    for table in (
                        "fonte",
                        "principio_ativo",
                        "sinonimo",
                        "fabricante",
                        "produto",
                        "registro",
                        "apresentacao",
                        "relacao_produto",
                    )
                }
        finally:
            conn.close()

    return ImportReport(
        source_url=meta.url,
        data_documento=data_documento,
        data_coleta=meta.data_coleta or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        etag=meta.etag,
        last_modified=meta.last_modified,
        rows_read=rows_read,
        rows_imported=rows_imported,
        rows_rejected=sum(rejection_counter.values()),
        rejection_reasons=dict(rejection_counter),
        rejected_samples=rejected_samples,
        counts=counts,
        relacoes_breakdown=relacoes_breakdown,
    )


def _insert_relations(
    conn: sqlite3.Connection,
    fonte_id: int,
    produto_catalog: list[tuple[int, str, str, int | None, str, str]],
    pending_relations: list[tuple[int, int | None, str, str]],
) -> dict[str, int]:
    """Resolve DS_REFERENCIA contra o catálogo de produtos e grava relacao_produto."""
    # Agrupa candidatos por nome_normalizado, ordenando por prioridade:
    # não-genérico/não-similar > ativo > menor id
    by_name: dict[str, list[tuple[int, str, int | None, str, str]]] = {}
    for prod_id, nome_norm, cat_norm, pa_id, sit_norm, nome_orig in produto_catalog:
        by_name.setdefault(nome_norm, []).append((prod_id, cat_norm, pa_id, sit_norm, nome_orig))

    def _pick_reference(ref_name: str, child_pa_id: int | None) -> tuple[int | None, str | None]:
        candidates = by_name.get(normalize_key(ref_name))
        if not candidates:
            return None, None

        def _score(cand: tuple[int, str, int | None, str, str]) -> tuple[int, int, int, int]:
            cid, ccat, cpa, csit, _ = cand
            not_gen_sim = 0 if ccat not in ("generico", "similar") else 1
            same_pa = 0 if (child_pa_id is not None and cpa == child_pa_id) else 1
            is_active = 0 if csit == "ativo" else 1
            return (not_gen_sim, same_pa, is_active, cid)

        best = min(candidates, key=_score)
        return best[0], best[4]

    stats = {
        "referencia": 0,
        "generico": 0,
        "similar": 0,
        "generico_resolvido": 0,
        "similar_resolvido": 0,
        "referencia_nao_encontrada": 0,
    }
    referenced_products: dict[int, str] = {}

    for prod_id, pa_id, tipo_rel, ref_texto in pending_relations:
        ref_id, ref_nome_real = _pick_reference(ref_texto, pa_id)
        if ref_id is not None:
            referenced_products[ref_id] = ref_nome_real or ref_texto
            if tipo_rel == "generico":
                stats["generico_resolvido"] += 1
            else:
                stats["similar_resolvido"] += 1
        else:
            stats["referencia_nao_encontrada"] += 1

        # Regra explícita: similares sempre 'nao_confirmada' (fonte não confirma RDC 58/2014).
        # Genéricos registrados com referência indicada: 'confirmada' (Lei 9.787/1999).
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
        stats[tipo_rel] += 1

    # Marca como 'referencia' os produtos efetivamente referenciados por algum genérico/similar
    for ref_id, ref_nome in referenced_products.items():
        conn.execute(
            """
            INSERT INTO relacao_produto (
                produto_id, produto_referencia_id, referencia_nome_origem,
                tipo, intercambialidade, fonte_id
            ) VALUES (?, ?, ?, 'referencia', 'nao_confirmada', ?)
            """,
            (ref_id, ref_id, ref_nome, fonte_id),
        )
        stats["referencia"] += 1

    return stats
