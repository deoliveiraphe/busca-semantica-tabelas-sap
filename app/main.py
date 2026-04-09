"""
main.py — FastAPI application for SAP Semantic Search.

Endpoints:
  GET  /health              → service status + doc count
  GET  /search?q=&top_k=   → semantic search
  GET  /table/{name}        → all fields of a table
  POST /ingest              → scrape + embed + index tables
"""
from __future__ import annotations

import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# ── Configure logging ─────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)

# ── Local modules ─────────────────────────────────────────────────────────────
from app import embedder, search, rag
from app import enricher
from app import uploader
from ingest.scraper import scrape_tables


# ── Lifespan: warm up model on startup ───────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    eager_warmup = os.getenv("EAGER_WARMUP", "0") == "1"
    if eager_warmup:
        logger.info("EAGER_WARMUP=1: warming up embedding model…")
        try:
            embedder.warmup()
        except Exception:
            # Keep API alive even if embeddings are temporarily unavailable.
            logger.exception("Embedding warmup failed; search/ingest will retry on demand.")

        logger.info("EAGER_WARMUP=1: warming up LLM…")
        try:
            rag.warmup()
        except Exception:
            # Keep API alive even if the local LLM cannot be loaded at startup.
            logger.exception("LLM warmup failed; API will continue without chat until retry.")
    else:
        logger.info("EAGER_WARMUP disabled; models will load on first request.")

    logger.info("Startup complete.")
    yield
    logger.info("Shutting down.")


# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="SAP Table Semantic Search",
    description="Busca semântica sobre campos e tabelas SAP usando sentence-transformers + ChromaDB.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    # Dev mode: frontend can run on localhost/127.0.0.1 with dynamic Vite ports.
    # This API does not rely on browser cookies/session credentials.
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class IngestRequest(BaseModel):
    tables: list[str] = Field(
        ...,
        min_length=1,
        description="List of SAP table names to scrape and index.",
        examples=[["QMEL", "VBAK", "MARA"]],
    )


class IngestResponse(BaseModel):
    indexed:   int
    failed:    list[str]
    doc_count: int
    ai_enriched: int = 0
    uploaded_used: int = 0


class DatasetInfo(BaseModel):
    id: str
    filename: str
    source: str
    upload_timestamp: int
    tables: list[str]
    total_fields: int
    ai_enriched: int


class UploadDatasetResponse(BaseModel):
    dataset_id: str
    table_name: str
    filename: str
    indexed: int
    ai_enriched: int
    doc_count: int


class DatasetDeleteResponse(BaseModel):
    deleted: bool
    removed_documents: int


class DatasetReprocessResponse(BaseModel):
    reprocessed: bool
    document_count: int


class TableManagementInfo(BaseModel):
    table_name: str
    total_documents: int
    uploaded_documents: int
    sap_documents: int
    ai_enriched: int
    datasets: list[str]
    last_upload_timestamp: int


class TableDeleteResponse(BaseModel):
    table_name: str
    source: str
    removed_documents: int
    doc_count: int


class SearchResult(BaseModel):
    table:       str
    field:       str
    description: str
    description_source: str | None = None
    description_confidence: float | None = None
    data_source: str | None = None
    dataset_id: str | None = None
    sample_values_masked: str | None = None
    datatype:    str
    score:       float


class TableField(BaseModel):
    field:       str
    datatype:    str
    length:      int | None
    description: str
    description_source: str | None = None
    description_confidence: float | None = None
    data_source: str | None = None
    dataset_id: str | None = None
    sample_values_masked: str | None = None


class HealthResponse(BaseModel):
    status:         str
    document_count: int


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Pergunta do usuário")
    context: list[SearchResult] = Field(..., description="Hits do ChromaDB retornados via busca")


class ChatResponse(BaseModel):
    answer: str


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    """Service health check and document count."""
    return HealthResponse(status="ok", document_count=search.count())


@app.get("/search", response_model=list[SearchResult], tags=["search"])
def semantic_search(
    q: str = Query(..., min_length=1, description="Natural-language search query"),
    top_k: int = Query(10, ge=1, le=50, description="Number of results to return"),
) -> list[SearchResult]:
    """Semantic search over indexed SAP table fields."""
    if not q.strip():
        raise HTTPException(status_code=422, detail="Query cannot be empty.")

    logger.info("Search query: %r  top_k=%d", q, top_k)
    try:
        embedding = embedder.encode([q.strip()])[0]
        hits = search.query(embedding, top_k=top_k)
    except Exception as e:
        logger.warning("Semantic search unavailable, using keyword fallback: %s", e)

        hits = search.keyword_query(q.strip(), top_k=top_k)
        if hits:
            return [SearchResult(**h) for h in hits]

        q_norm = q.strip().upper()

        # Fallback 1: if query looks like a table name, return its fields.
        table_fields = search.get_table_fields(q_norm)
        if table_fields:
            fallback_hits = [
                {
                    "table": q_norm,
                    "field": f.get("field", ""),
                    "description": f.get("description", ""),
                    "description_source": f.get("description_source", None),
                    "description_confidence": f.get("description_confidence", None),
                    "datatype": f.get("datatype", ""),
                    "score": 1.0,
                }
                for f in table_fields[:top_k]
            ]
            return [SearchResult(**h) for h in fallback_hits]

        # Fallback 2: table-name substring match.
        tables = search.get_all_tables()
        matched_tables = [t for t in tables if q_norm in t]

        fallback_hits = [
            {
                "table": t,
                "field": "",
                "description": "Matched by table name while semantic model is unavailable.",
                "description_source": "fallback",
                "description_confidence": 0.3,
                "datatype": "",
                "score": 0.5,
            }
            for t in matched_tables[:top_k]
        ]
        return [SearchResult(**h) for h in fallback_hits]

    return [SearchResult(**h) for h in hits]


@app.get("/tables", response_model=list[str], tags=["system"])
def get_tables() -> list[str]:
    """Return all table names currently indexed inside the Vector DB."""
    return search.get_all_tables()


@app.get("/table/{name}", response_model=list[TableField], tags=["search"])
def get_table(name: str) -> list[TableField]:
    """Return all indexed fields of a SAP table."""
    name = name.strip().upper()
    logger.info("Fetch table: %s", name)

    fields = search.get_table_fields(name)
    if search.has_uploaded_table(name):
        # When uploaded data exists, prioritize it in details panel.
        uploaded_fields = search.get_table_fields(name, ingestion_source="uploaded")
        if uploaded_fields:
            fields = uploaded_fields

    if not fields:
        raise HTTPException(
            status_code=404,
            detail=f"Table '{name}' not found. Make sure it has been ingested.",
        )

    return [TableField(**f) for f in fields]


@app.post("/chat", response_model=ChatResponse, tags=["search"])
def chat(body: ChatRequest) -> ChatResponse:
    """Uses the LLM to generate an answer based on RAG context."""
    logger.info("Chat query: %r", body.query)
    # Convert SearchResult back to dict for the LLM
    context_dicts = [h.model_dump() for h in body.context]
    try:
        answer = rag.generate_answer(body.query, context_dicts)
    except Exception as e:
        logger.exception("Chat generation failed")
        raise HTTPException(status_code=503, detail=f"Chat temporarily unavailable: {e}")
    return ChatResponse(answer=answer)


@app.post("/ingest", response_model=IngestResponse, tags=["ingest"])
def ingest(body: IngestRequest) -> IngestResponse:
    """Scrape, embed and index a list of SAP tables from leanx.eu.

    Idempotent — re-ingesting the same table updates existing documents.
    """
    table_names = [t.strip().upper() for t in body.tables if t.strip()]
    logger.info("Ingesting %d tables: %s", len(table_names), table_names)

    all_documents:  list[str]  = []
    all_metadatas:  list[dict] = []
    all_ids:        list[str]  = []
    failed:         list[str]  = []
    ai_enriched:    int        = 0
    uploaded_used:  int        = 0

    prefer_uploaded_data = os.getenv("PREFER_UPLOADED_DATA", "1") == "1"

    # ── Scrape ────────────────────────────────────────────────────────────────
    seen_ids = set()
    tables_to_scrape: list[str] = []
    for table_name in table_names:
        if prefer_uploaded_data and search.has_uploaded_table(table_name):
            logger.info("Using uploaded dataset for %s; skipping SAP scrape", table_name)
            uploaded_used += 1
            continue
        tables_to_scrape.append(table_name)

    for table_name, result in scrape_tables(tables_to_scrape):
        if isinstance(result, Exception):
            logger.error("Skipping %s — %s", table_name, result)
            failed.append(table_name)
            continue

        if not result:
            logger.warning("No fields scraped for %s", table_name)
            failed.append(table_name)
            continue

        for field in result:
            base_id = f"{field['table_name']}_{field['field_name']}"
            doc_id = base_id
            counter = 1
            while doc_id in seen_ids:
                doc_id = f"{base_id}_{counter}"
                counter += 1
            seen_ids.add(doc_id)

            enriched = enricher.enrich_description(
                table_name=field["table_name"],
                field_name=field["field_name"],
                datatype=field["datatype"] or "",
                description=field.get("description", "") or "",
            )

            final_description = enriched.get("description", "") or ""
            description_source = enriched.get("description_source", "empty")
            description_confidence = float(enriched.get("description_confidence", 0.0) or 0.0)

            if description_source.startswith("ai-"):
                ai_enriched += 1

            doc_parts = [
                f"Tabela {field['table_name']}",
                f"campo {field['field_name']}",
            ]
            if final_description:
                doc_parts.append(final_description)
            if field["datatype"]:
                doc_parts.append(f"tipo {field['datatype']}")
            if field["length"]:
                doc_parts.append(f"tamanho {field['length']}")
            document = " | ".join(doc_parts)

            all_documents.append(document)
            all_metadatas.append({
                "table_name":  field["table_name"],
                "field_name":  field["field_name"],
                "datatype":    field["datatype"] or "",
                "length":      field["length"] if field["length"] is not None else 0,
                "description": final_description,
                "description_original": enriched.get("description_original", "") or "",
                "description_source": description_source,
                "description_confidence": round(description_confidence, 4),
                "ingestion_source": "sap-doc",
                "dataset_id": "sap-doc",
                "upload_filename": "leanx.eu",
                "upload_timestamp": 0,
                "sample_values_masked": "",
            })
            all_ids.append(doc_id)

    if not all_documents:
        return IngestResponse(
            indexed=0,
            failed=failed,
            doc_count=search.count(),
            ai_enriched=0,
            uploaded_used=uploaded_used,
        )

    # ── Embed (batch) ─────────────────────────────────────────────────────────
    logger.info("Embedding %d documents…", len(all_documents))
    try:
        embeddings = embedder.encode(all_documents)
    except Exception as e:
        logger.warning("Embedding unavailable during ingest; using zero-vector fallback: %s", e)
        embeddings = [[0.0] * embedder.EMBEDDING_DIM for _ in all_documents]

    # ── Upsert ────────────────────────────────────────────────────────────────
    logger.info("Upserting into ChromaDB…")
    total = search.upsert(
        documents=all_documents,
        embeddings=embeddings,
        metadatas=all_metadatas,
        ids=all_ids,
    )

    logger.info(
        "Ingest done — %d docs upserted, %d AI-enriched, %d failed, %d total in DB",
        len(all_documents), ai_enriched, len(failed), total,
    )
    return IngestResponse(
        indexed=len(all_documents),
        failed=failed,
        doc_count=total,
        ai_enriched=ai_enriched,
        uploaded_used=uploaded_used,
    )


@app.get("/datasets", response_model=list[DatasetInfo], tags=["ingest"])
def list_datasets() -> list[DatasetInfo]:
    """List uploaded datasets currently indexed in the vector store."""
    return [DatasetInfo(**d) for d in search.list_datasets()]


@app.post("/datasets", response_model=UploadDatasetResponse, tags=["ingest"])
async def upload_dataset(
    table_name: str = Form(..., min_length=1),
    file: UploadFile = File(...),
) -> UploadDatasetResponse:
    """Upload a CSV sample from SELECT * and index inferred field metadata."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required.")

    filename = file.filename
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are supported in this version.")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    parsed = uploader.parse_csv_table_sample(content, table_name=table_name)
    table = parsed["table_name"]
    fields = parsed["fields"]

    dataset_id = f"upload_{table}_{int(time.time())}"
    all_documents: list[str] = []
    all_metadatas: list[dict] = []
    all_ids: list[str] = []
    ai_enriched = 0

    for field in fields:
        enriched = enricher.enrich_description(
            table_name=table,
            field_name=field["field_name"],
            datatype=field["datatype"] or "",
            description=field.get("description", "") or "",
        )

        final_description = enriched.get("description", "") or ""
        description_source = enriched.get("description_source", "empty")
        confidence = float(enriched.get("description_confidence", 0.0) or 0.0)
        sample_values = field.get("sample_values_masked", [])
        sample_text = " | ".join(sample_values)

        if description_source.startswith("ai-"):
            ai_enriched += 1

        if sample_text:
            final_description = f"{final_description} Exemplos mascarados: {sample_text}".strip()

        document_parts = [
            f"Tabela {table}",
            f"campo {field['field_name']}",
        ]
        if final_description:
            document_parts.append(final_description)
        if field["datatype"]:
            document_parts.append(f"tipo {field['datatype']}")
        if field["length"]:
            document_parts.append(f"tamanho {field['length']}")
        document = " | ".join(document_parts)

        doc_id = f"{table}_{field['field_name']}"
        all_documents.append(document)
        all_ids.append(doc_id)
        all_metadatas.append(
            {
                "table_name": table,
                "field_name": field["field_name"],
                "datatype": field["datatype"] or "",
                "length": field["length"] if field["length"] is not None else 0,
                "description": final_description,
                "description_original": enriched.get("description_original", "") or "",
                "description_source": description_source,
                "description_confidence": round(confidence, 4),
                "ingestion_source": "uploaded",
                "dataset_id": dataset_id,
                "upload_filename": filename,
                "upload_timestamp": int(time.time()),
                "sample_values_masked": sample_text,
            }
        )

    try:
        embeddings = embedder.encode(all_documents)
    except Exception as e:
        logger.warning("Embedding unavailable during dataset upload; using zero vectors: %s", e)
        embeddings = [[0.0] * embedder.EMBEDDING_DIM for _ in all_documents]

    total = search.upsert(
        documents=all_documents,
        embeddings=embeddings,
        metadatas=all_metadatas,
        ids=all_ids,
    )

    return UploadDatasetResponse(
        dataset_id=dataset_id,
        table_name=table,
        filename=filename,
        indexed=len(all_documents),
        ai_enriched=ai_enriched,
        doc_count=total,
    )


@app.delete("/datasets/{dataset_id}", response_model=DatasetDeleteResponse, tags=["ingest"])
def delete_dataset(dataset_id: str) -> DatasetDeleteResponse:
    removed = search.delete_dataset(dataset_id)
    return DatasetDeleteResponse(deleted=True, removed_documents=removed)


@app.post("/datasets/{dataset_id}/reprocess", response_model=DatasetReprocessResponse, tags=["ingest"])
def reprocess_dataset(dataset_id: str) -> DatasetReprocessResponse:
    records = search.get_dataset_records(dataset_id)
    ids = records.get("ids", []) if records else []
    documents = records.get("documents", []) if records else []
    metadatas = records.get("metadatas", []) if records else []

    if not ids:
        raise HTTPException(status_code=404, detail=f"Dataset '{dataset_id}' not found.")

    try:
        embeddings = embedder.encode(documents)
    except Exception as e:
        logger.warning("Embedding unavailable during reprocess; using zero vectors: %s", e)
        embeddings = [[0.0] * embedder.EMBEDDING_DIM for _ in documents]

    search.upsert(
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
        ids=ids,
    )
    return DatasetReprocessResponse(reprocessed=True, document_count=len(ids))


@app.get("/management/tables", response_model=list[TableManagementInfo], tags=["ingest"])
def management_tables() -> list[TableManagementInfo]:
    """Return grouped table/document stats for administrative management."""
    return [TableManagementInfo(**row) for row in search.list_table_management()]


@app.delete("/management/tables/{table_name}", response_model=TableDeleteResponse, tags=["ingest"])
def delete_table_records(
    table_name: str,
    source: Literal["all", "uploaded", "sap-doc"] = Query(
        "all",
        description="Delete scope by data source.",
    ),
) -> TableDeleteResponse:
    """Delete indexed records for a table, optionally scoped by source."""
    cleaned_name = table_name.strip().upper()
    if not cleaned_name:
        raise HTTPException(status_code=400, detail="table_name cannot be empty.")

    ingestion_source = None if source == "all" else source
    removed = search.delete_table(cleaned_name, ingestion_source=ingestion_source)

    return TableDeleteResponse(
        table_name=cleaned_name,
        source=source,
        removed_documents=removed,
        doc_count=search.count(),
    )
