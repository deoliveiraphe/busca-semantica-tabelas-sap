"""
uploader.py - Parse uploaded table samples (CSV) and infer field metadata.
"""
from __future__ import annotations

import csv
import io
import re


MAX_INFER_ROWS = 5000
MAX_SAMPLE_VALUES = 4


def _decode_bytes(content: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="replace")


def _mask_value(value: str) -> str:
    v = (value or "").strip()
    if not v:
        return v

    # Email masking.
    if "@" in v and "." in v:
        user, _, domain = v.partition("@")
        if not user:
            return f"***@{domain}"
        return f"{user[:1]}***@{domain}"

    # Numeric identifiers (CNPJ/CPF-like and long IDs).
    if re.fullmatch(r"\d{11,}", v):
        return f"{v[:3]}***{v[-2:]}"

    # Generic long strings.
    if len(v) > 8:
        return f"{v[:2]}***{v[-2:]}"
    if len(v) > 4:
        return f"{v[:1]}***{v[-1:]}"
    return "***"


def _infer_datatype(values: list[str]) -> str:
    non_empty = [v.strip() for v in values if (v or "").strip()]
    if not non_empty:
        return "CHAR"

    if all(re.fullmatch(r"\d{8}", v) for v in non_empty):
        return "DATS"
    if all(re.fullmatch(r"\d+", v) for v in non_empty):
        return "NUMC"
    if all(re.fullmatch(r"\d+(\.\d+)?", v) for v in non_empty):
        return "DEC"
    if all(v.upper() in {"X", "Y", "N", "TRUE", "FALSE", "0", "1"} for v in non_empty):
        return "BOOLEAN"
    return "CHAR"


def parse_csv_table_sample(content: bytes, table_name: str) -> dict:
    """Parse CSV content from a SELECT * export and infer field-level metadata."""
    text = _decode_bytes(content)
    reader = csv.DictReader(io.StringIO(text))

    if not reader.fieldnames:
        raise ValueError("CSV sem cabeçalho. Envie um arquivo com nomes de colunas na primeira linha.")

    table = table_name.strip().upper()
    fields_data: dict[str, dict] = {}
    normalized_fields = [str(name).strip() for name in reader.fieldnames if str(name).strip()]

    if not normalized_fields:
        raise ValueError("Nenhuma coluna válida encontrada no CSV.")

    for field in normalized_fields:
        fields_data[field] = {
            "values": [],
            "max_len": 0,
            "non_null": 0,
            "samples": [],
            "samples_masked": [],
        }

    row_count = 0
    for row in reader:
        row_count += 1
        if row_count > MAX_INFER_ROWS:
            break

        for field in normalized_fields:
            raw = row.get(field, "")
            value = "" if raw is None else str(raw).strip()
            if not value:
                continue

            fd = fields_data[field]
            fd["values"].append(value)
            fd["non_null"] += 1
            fd["max_len"] = max(fd["max_len"], len(value))

            if len(fd["samples"]) < MAX_SAMPLE_VALUES:
                fd["samples"].append(value)
                fd["samples_masked"].append(_mask_value(value))

    inferred_fields: list[dict] = []
    for field in normalized_fields:
        fd = fields_data[field]
        dtype = _infer_datatype(fd["values"])
        length = fd["max_len"] if fd["max_len"] > 0 else None

        inferred_fields.append(
            {
                "table_name": table,
                "field_name": field,
                "datatype": dtype,
                "length": length,
                "description": "",
                "sample_values_masked": fd["samples_masked"],
                "non_null": fd["non_null"],
            }
        )

    return {
        "table_name": table,
        "row_count": row_count,
        "fields": inferred_fields,
    }
