"""
search.py — ChromaDB client layer.

Uses HttpClient to connect to the chromadb container (or localhost in dev).
Collection: "sap_tables"
Distance space: cosine  →  score = 1 - distance  (higher = more similar)
"""
from __future__ import annotations

import logging
import os
import re
from collections import defaultdict

import chromadb
from chromadb.config import Settings

logger = logging.getLogger(__name__)

COLLECTION_NAME = "sap_tables"

_client: chromadb.HttpClient | None = None
_collection = None


def _get_collection():
    global _client, _collection
    if _collection is None:
        host = os.getenv("CHROMA_HOST", "localhost")
        port = int(os.getenv("CHROMA_PORT", "8000"))

        logger.info("Connecting to ChromaDB at %s:%s", host, port)
        _client = chromadb.HttpClient(
            host=host,
            port=port,
            settings=Settings(anonymized_telemetry=False),
        )
        _client.heartbeat()  # fail fast if not reachable
        logger.info("ChromaDB connected OK")

        _collection = _client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(
            "Collection '%s' ready — %d docs", COLLECTION_NAME, _collection.count()
        )
    return _collection


# ── Public API ────────────────────────────────────────────────────────────────

def upsert(
    *,
    documents: list[str],
    embeddings: list[list[float]],
    metadatas: list[dict],
    ids: list[str],
) -> int:
    """Index (or update) documents in the collection.

    Returns the total document count after upsert.
    """
    col = _get_collection()
    col.upsert(
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
        ids=ids,
    )
    return col.count()


def query(embedding: list[float], top_k: int = 10) -> list[dict]:
    """Semantic search — returns top_k most similar documents.

    Each result dict has:
        table, field, description, datatype, length, score
    """
    col = _get_collection()
    n = min(top_k, col.count()) if col.count() > 0 else 1

    results = col.query(
        query_embeddings=[embedding],
        n_results=n,
        include=["metadatas", "distances"],
    )

    hits = []
    metadatas_list = results["metadatas"][0]
    distances_list  = results["distances"][0]

    for meta, dist in zip(metadatas_list, distances_list):
        # cosine distance ∈ [0, 2];  similarity = 1 - distance (clamped)
        score = round(max(0.0, min(1.0, 1.0 - dist)), 4)
        hits.append({
            "table":       meta.get("table_name", ""),
            "field":       meta.get("field_name", ""),
            "description": meta.get("description", ""),
            "description_source": meta.get("description_source", None),
            "description_confidence": meta.get("description_confidence", None),
            "data_source": meta.get("ingestion_source", "sap-doc"),
            "dataset_id": meta.get("dataset_id", None),
            "sample_values_masked": meta.get("sample_values_masked", ""),
            "datatype":    meta.get("datatype", ""),
            "score":       score,
        })

    # Sorted descending by score (ChromaDB returns by distance asc already)
    hits.sort(key=lambda h: h["score"], reverse=True)
    return hits


def get_table_fields(table_name: str, ingestion_source: str | None = None) -> list[dict]:
    """Return all indexed fields for a given table (unordered)."""
    col = _get_collection()
    results = col.get(
        where={"table_name": table_name},
        include=["metadatas"],
    )

    fields = []
    for meta in results["metadatas"]:
        if ingestion_source and meta.get("ingestion_source") != ingestion_source:
            continue
        fields.append({
            "field":       meta.get("field_name", ""),
            "datatype":    meta.get("datatype", ""),
            "length":      meta.get("length"),
            "description": meta.get("description", ""),
            "description_source": meta.get("description_source", None),
            "description_confidence": meta.get("description_confidence", None),
            "data_source": meta.get("ingestion_source", "sap-doc"),
            "dataset_id": meta.get("dataset_id", None),
            "sample_values_masked": meta.get("sample_values_masked", ""),
        })

    # Preserve original field order if available
    fields.sort(key=lambda f: f.get("field", ""))
    return fields


def get_all_tables() -> list[str]:
    """Return a unique, sorted list of all table names ingested into the system."""
    col = _get_collection()
    results = col.get(include=["metadatas"])
    
    if not results or not results["metadatas"]:
        return []
        
    tables = {m["table_name"] for m in results["metadatas"] if m and "table_name" in m}
    return sorted(list(tables))


def keyword_query(text: str, top_k: int = 10) -> list[dict]:
    """Fallback search when embeddings are unavailable.

    Scores by token overlap against table/field/description metadata.
    """
    q = (text or "").strip().upper()
    if not q:
        return []

    tokens = [t for t in re.split(r"\W+", q) if len(t) >= 2]

    col = _get_collection()
    results = col.get(include=["metadatas"])
    metadatas = results.get("metadatas", []) if results else []

    ranked: list[dict] = []
    for meta in metadatas:
        if not meta:
            continue

        table_name = str(meta.get("table_name", "")).upper()
        field_name = str(meta.get("field_name", "")).upper()
        description = str(meta.get("description", "")).upper()

        raw_score = 0.0
        if q in description:
            raw_score += 3.0
        if q in field_name:
            raw_score += 2.0
        if q in table_name:
            raw_score += 1.2

        for tok in tokens:
            if tok in description:
                raw_score += 1.8
            if tok in field_name:
                raw_score += 1.4
            if tok in table_name:
                raw_score += 0.8

        if raw_score <= 0:
            continue

        score = round(min(1.0, raw_score / 8.0), 4)
        ranked.append(
            {
                "table": meta.get("table_name", ""),
                "field": meta.get("field_name", ""),
                "description": meta.get("description", ""),
                "description_source": meta.get("description_source", None),
                "description_confidence": meta.get("description_confidence", None),
                "data_source": meta.get("ingestion_source", "sap-doc"),
                "dataset_id": meta.get("dataset_id", None),
                "sample_values_masked": meta.get("sample_values_masked", ""),
                "datatype": meta.get("datatype", ""),
                "score": score,
            }
        )

    ranked.sort(key=lambda h: h["score"], reverse=True)
    return ranked[:top_k]


def count() -> int:
    """Total number of indexed documents."""
    try:
        col = _get_collection()
        return col.count()
    except Exception:
        return 0


def has_uploaded_table(table_name: str) -> bool:
    table = table_name.strip().upper()
    fields = get_table_fields(table, ingestion_source="uploaded")
    return len(fields) > 0


def list_datasets() -> list[dict]:
    col = _get_collection()
    results = col.get(include=["metadatas"])
    metas = results.get("metadatas", []) if results else []

    grouped: dict[str, dict] = defaultdict(
        lambda: {
            "id": "",
            "filename": "",
            "source": "uploaded",
            "upload_timestamp": 0,
            "total_fields": 0,
            "tables": set(),
            "ai_enriched": 0,
        }
    )

    for meta in metas:
        if not meta:
            continue
        if meta.get("ingestion_source") != "uploaded":
            continue

        dataset_id = str(meta.get("dataset_id", "")).strip()
        if not dataset_id:
            continue

        group = grouped[dataset_id]
        group["id"] = dataset_id
        group["filename"] = str(meta.get("upload_filename", "dataset.csv"))
        group["upload_timestamp"] = int(meta.get("upload_timestamp", 0) or 0)
        group["total_fields"] += 1

        table_name = str(meta.get("table_name", "")).strip()
        if table_name:
            group["tables"].add(table_name)

        if str(meta.get("description_source", "")).startswith("ai-"):
            group["ai_enriched"] += 1

    datasets = []
    for data in grouped.values():
        datasets.append(
            {
                "id": data["id"],
                "filename": data["filename"],
                "source": "uploaded",
                "upload_timestamp": data["upload_timestamp"],
                "tables": sorted(list(data["tables"])),
                "total_fields": data["total_fields"],
                "ai_enriched": data["ai_enriched"],
            }
        )

    datasets.sort(key=lambda d: d["upload_timestamp"], reverse=True)
    return datasets


def get_dataset_records(dataset_id: str) -> dict:
    col = _get_collection()
    # Chroma returns ids by default; request documents+metadatas for reprocessing.
    return col.get(where={"dataset_id": dataset_id}, include=["documents", "metadatas"])


def delete_dataset(dataset_id: str) -> int:
    records = get_dataset_records(dataset_id)
    ids = records.get("ids", []) if records else []
    if not ids:
        return 0

    col = _get_collection()
    col.delete(ids=ids)
    return len(ids)
