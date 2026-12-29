import csv
import io
import unicodedata
from typing import Any

from openpyxl import Workbook, load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.equipment import Equipment
from app.schemas.equipment import (
    EquipmentCreate,
    SpreadsheetImportError,
    SpreadsheetImportResult,
)

HEADER_ALIASES = {
    "nome": {"nome", "equipamento", "nome_referencia", "chave", "name", "equipment"},
    "aliases": {"aliases", "sinonimos", "sinonimo", "apelidos", "nomes_alternativos", "tags"},
    "categoria_setor": {"categoria_setor", "categoria", "setor", "setor_padrao", "category", "sector"},
    "template_descricao": {
        "template_descricao",
        "template",
        "descricao",
        "descricao_tecnica",
        "texto_padrao",
        "description",
    },
    "notas": {"notas", "observacoes", "observacao", "notes"},
}


def _normalize_header(text: Any) -> str:
    raw = str(text or "").strip().lower()
    raw = unicodedata.normalize("NFD", raw)
    raw = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")
    raw = raw.replace(" ", "_").replace("-", "_").replace("/", "_")
    while "__" in raw:
        raw = raw.replace("__", "_")
    return raw.strip("_")


def _map_columns(headers: list[Any]) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for idx, h in enumerate(headers):
        norm = _normalize_header(h)
        for canonical, candidates in HEADER_ALIASES.items():
            if norm in candidates and canonical not in mapping:
                mapping[canonical] = idx
    return mapping


def _parse_aliases(raw_value: Any) -> list[str]:
    text = str(raw_value or "").strip()
    if not text:
        return []
    # Prefer semicolon or pipe; fallback to newline
    if ";" in text:
        parts = text.split(";")
    elif "|" in text:
        parts = text.split("|")
    elif "\n" in text:
        parts = text.splitlines()
    else:
        parts = [text]
    return [p.strip() for p in parts if p.strip()]


def _read_rows_from_xlsx(content: bytes) -> tuple[list[Any], list[tuple[int, list[Any]]]]:
    wb = load_workbook(filename=io.BytesIO(content), read_only=True, data_only=True)
    ws = wb.active
    rows_iter = ws.iter_rows(values_only=True)
    headers = list(next(rows_iter, ()))
    data_rows: list[tuple[int, list[Any]]] = []
    for row_idx, row in enumerate(rows_iter, start=2):
        values = list(row)
        if any(str(v or "").strip() for v in values):
            data_rows.append((row_idx, values))
    wb.close()
    return headers, data_rows


def _read_rows_from_csv(content: bytes) -> tuple[list[Any], list[tuple[int, list[Any]]]]:
    text: str
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("Não foi possível decodificar o arquivo CSV (use UTF-8 ou Latin-1).")

    sample = text[:2048]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=";,\t")
    except csv.Error:
        dialect = csv.excel
        dialect.delimiter = ";" if sample.count(";") > sample.count(",") else ","

    reader = csv.reader(io.StringIO(text), dialect)
    headers = next(reader, [])
    data_rows: list[tuple[int, list[Any]]] = []
    for row_idx, row in enumerate(reader, start=2):
        if any(cell.strip() for cell in row):
            data_rows.append((row_idx, row))
    return headers, data_rows


def import_equipments_from_spreadsheet(
    db: Session,
    filename: str,
    content: bytes,
    update_existing: bool = True,
) -> SpreadsheetImportResult:
    lower = filename.lower()
    if lower.endswith(".xlsx"):
        headers, rows = _read_rows_from_xlsx(content)
    elif lower.endswith(".csv"):
        headers, rows = _read_rows_from_csv(content)
    else:
        raise ValueError("Formato não suportado. Envie um arquivo .xlsx ou .csv.")

    col_map = _map_columns(headers)
    if "nome" not in col_map:
        raise ValueError(
            'Coluna obrigatória "nome" (ou "equipamento") não encontrada no cabeçalho da planilha.'
        )

    existing_by_key = {
        eq.nome.casefold(): eq
        for eq in db.execute(select(Equipment)).scalars().all()
    }

    created = 0
    updated = 0
    skipped = 0
    errors: list[SpreadsheetImportError] = []

    def _cell(values: list[Any], key: str) -> str:
        idx = col_map.get(key)
        if idx is None or idx >= len(values):
            return ""
        val = values[idx]
        return "" if val is None else str(val).strip()

    for row_num, values in rows:
        try:
            nome = _cell(values, "nome")
            if not nome:
                skipped += 1
                continue

            payload = EquipmentCreate(
                nome=nome,
                aliases=_parse_aliases(_cell(values, "aliases")),
                categoria_setor=_cell(values, "categoria_setor"),
                template_descricao=_cell(values, "template_descricao"),
                notas=_cell(values, "notas"),
            )

            key = payload.nome.casefold()
            existing = existing_by_key.get(key)
            if existing:
                if not update_existing:
                    skipped += 1
                    continue
                if payload.aliases:
                    existing.aliases = payload.aliases
                if payload.categoria_setor:
                    existing.categoria_setor = payload.categoria_setor
                if payload.template_descricao:
                    existing.template_descricao = payload.template_descricao
                if payload.notas:
                    existing.notas = payload.notas
                updated += 1
            else:
                new_eq = Equipment(
                    nome=payload.nome,
                    categoria_setor=payload.categoria_setor,
                    template_descricao=payload.template_descricao,
                    notas=payload.notas,
                )
                new_eq.aliases = payload.aliases
                db.add(new_eq)
                existing_by_key[key] = new_eq
                created += 1
        except Exception as exc:  # noqa: BLE001
            errors.append(SpreadsheetImportError(row=row_num, message=str(exc)))

    db.commit()

    return SpreadsheetImportResult(
        filename=filename,
        total_rows=len(rows),
        created=created,
        updated=updated,
        skipped=skipped,
        errors=errors,
    )


def generate_xlsx_template() -> bytes:
    """Generate a ready-to-fill Excel template for bulk equipment import."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Equipamentos"
    ws.append(["nome", "aliases", "categoria_setor", "template_descricao", "notas"])
    ws.append(
        [
            "Tanque de Salga",
            "Tanques Variados - Tanque de Salga; Tanque Salga",
            "CÂMARA FRIA DE SALGA",
            "{{quantidade}} unidade(s) de {{nome}} (TAG {{tag}}) no setor {{setor}}, capacidade {{capacidade}} {{unidade}}.",
            "Separe múltiplos aliases com ponto e vírgula (;)",
        ]
    )
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def generate_csv_template() -> bytes:
    """Generate a UTF-8 BOM CSV template (semicolon-delimited for Excel PT-BR)."""
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")
    writer.writerow(["nome", "aliases", "categoria_setor", "template_descricao", "notas"])
    writer.writerow(
        [
            "Tanque de Salga",
            "Tanques Variados - Tanque de Salga; Tanque Salga",
            "CÂMARA FRIA DE SALGA",
            "{{quantidade}} unidade(s) de {{nome}} (TAG {{tag}}) no setor {{setor}}, capacidade {{capacidade}} {{unidade}}.",
            "Separe múltiplos aliases com ponto e vírgula (;)",
        ]
    )
    return output.getvalue().encode("utf-8-sig")
