"""
enricher.py - Field description enrichment for SAP metadata.

Goal:
- Fill empty field descriptions during ingestion.
- Preserve provenance/confidence for transparency in UI.
"""
from __future__ import annotations

import logging
import os
import re

from app import rag

logger = logging.getLogger(__name__)

ENABLE_INGEST_ENRICHMENT = os.getenv("ENABLE_INGEST_ENRICHMENT", "1") == "1"
ENRICH_ONLY_EMPTY_DESCRIPTIONS = os.getenv("ENRICH_ONLY_EMPTY_DESCRIPTIONS", "1") == "1"
ENABLE_LLM_ENRICHMENT = os.getenv("ENABLE_LLM_ENRICHMENT", "0") == "1"


TOKEN_HINTS: dict[str, str] = {
    "CNPJ": "Numero de identificacao fiscal da empresa (CNPJ/CPF conforme configuracao).",
    "CPF": "Numero de identificacao fiscal da pessoa (CPF/CNPJ conforme configuracao).",
    "STCD": "Identificador fiscal do cliente (ex.: CNPJ, CPF ou VAT, conforme pais).",
    "TAX": "Identificador fiscal/tributario do cliente.",
    "VAT": "Numero de VAT/identificacao fiscal para tributacao.",
    "KUNNR": "Identificador principal do cliente no SAP.",
    "NAME": "Nome do cliente ou da organizacao.",
    "ORT": "Cidade relacionada ao endereco do cliente.",
    "PSTL": "Codigo postal (CEP) do endereco do cliente.",
    "LAND": "Codigo do pais do cliente.",
    "REGIO": "Estado/regiao do endereco do cliente.",
    "TEL": "Numero de telefone para contato.",
    "SMTP": "Endereco de e-mail para contato.",
    "ADR": "Referencia ou dados de endereco do cliente.",
    "BANK": "Dados bancarios vinculados ao cliente.",
    "IBAN": "IBAN da conta bancaria vinculada ao cliente.",
    "KTOKD": "Grupo de contas/classificacao do cliente.",
}


def _tokenize_field_name(field_name: str) -> list[str]:
    """Split SAP-style technical field names into coarse tokens."""
    normalized = re.sub(r"[^A-Z0-9]+", "_", (field_name or "").upper())
    tokens: list[str] = []
    for part in normalized.split("_"):
        if not part:
            continue
        tokens.extend(re.findall(r"[A-Z]+|\d+", part))
    return tokens


def _heuristic_description(table_name: str, field_name: str, datatype: str) -> tuple[str, float]:
    tokens = _tokenize_field_name(field_name)

    hints: list[str] = []
    for tok in tokens:
        if tok in TOKEN_HINTS:
            hints.append(TOKEN_HINTS[tok])

    if hints:
        uniq_hints = []
        seen = set()
        for h in hints:
            if h in seen:
                continue
            seen.add(h)
            uniq_hints.append(h)

        text = " ".join(uniq_hints)
        confidence = 0.78 if any(t in {"CNPJ", "CPF", "STCD", "KUNNR"} for t in tokens) else 0.66
        return text, confidence

    fallback = (
        f"Campo tecnico {field_name} da tabela {table_name}. "
        f"Tipo de dado SAP: {datatype or 'N/A'}."
    )
    return fallback, 0.42


def _llm_description(table_name: str, field_name: str, datatype: str) -> str:
    """Try to generate a concise PT-BR business description using local LLM."""
    return rag.generate_field_description(
        table_name=table_name,
        field_name=field_name,
        datatype=datatype,
    )


def enrich_description(
    *,
    table_name: str,
    field_name: str,
    datatype: str,
    description: str,
) -> dict:
    """Return enriched description payload with provenance metadata."""
    original = (description or "").strip()

    if original:
        if not ENABLE_INGEST_ENRICHMENT:
            return {
                "description": original,
                "description_original": original,
                "description_source": "scraped",
                "description_confidence": 1.0,
            }
        if ENRICH_ONLY_EMPTY_DESCRIPTIONS:
            return {
                "description": original,
                "description_original": original,
                "description_source": "scraped",
                "description_confidence": 1.0,
            }

    if not ENABLE_INGEST_ENRICHMENT:
        return {
            "description": original,
            "description_original": original,
            "description_source": "empty",
            "description_confidence": 0.0,
        }

    if ENABLE_LLM_ENRICHMENT:
        try:
            llm_text = _llm_description(table_name, field_name, datatype).strip()
            if llm_text:
                return {
                    "description": llm_text,
                    "description_original": original,
                    "description_source": "ai-llm",
                    "description_confidence": 0.82,
                }
        except Exception as e:
            logger.warning("LLM enrichment failed for %s.%s: %s", table_name, field_name, e)

    heuristic_text, confidence = _heuristic_description(table_name, field_name, datatype)
    return {
        "description": heuristic_text,
        "description_original": original,
        "description_source": "ai-heuristic",
        "description_confidence": confidence,
    }
