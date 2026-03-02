# ─────────────────────────────────────────────────────────────
# Hackathon Backend — Production Dockerfile
# Builds a self-contained image with all AI models pre-loaded.
# ─────────────────────────────────────────────────────────────

FROM python:3.10-slim AS builder

# System deps for llama-cpp-python (C++ build) and faiss-cpu
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    cmake \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps first (layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Final stage ──────────────────────────────────────────────
FROM python:3.10-slim

# Runtime deps (libgomp needed by llama-cpp-python)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.10/site-packages /usr/local/lib/python3.10/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy project files
COPY ai/ ./ai/
COPY app/ ./app/

# HuggingFace token for model download (pass via --build-arg)
ARG HF_TOKEN
ENV HF_TOKEN=${HF_TOKEN}

# Download LLM model at build time (~4.9 GB)
RUN mkdir -p models && \
    python -c "from huggingface_hub import hf_hub_download; hf_hub_download(repo_id='lmstudio-community/Meta-Llama-3-8B-Instruct-GGUF', filename='Meta-Llama-3-8B-Instruct-Q4_K_M.gguf', local_dir='models')"

# Pre-cache sentence-transformers model (no download at runtime)
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
