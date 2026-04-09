# ── Base image ───────────────────────────────────────────────────────────────
FROM python:3.11-slim

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

# ── Python deps ───────────────────────────────────────────────────────────────
# Install CPU-only torch first to keep image size manageable
RUN pip install --no-cache-dir \
    torch --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Pre-download models ──────────────────────────────────────────────────
# Note: Build-time download is disabled to avoid 429 Too Many Requests 
# from HuggingFace. Models will download on the first run.
ENV HF_HOME=/workspace/.hf_cache

# ── App code ──────────────────────────────────────────────────────────────────
COPY app/    ./app/
COPY ingest/ ./ingest/

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
