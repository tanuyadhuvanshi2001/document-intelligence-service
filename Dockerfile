FROM python:3.11-slim

WORKDIR /app

# system deps needed for sentence-transformers / chromadb build steps
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# Install the CPU-only build of torch first, from PyTorch's own CPU wheel
# index. Without this, pip resolves the default (GPU/CUDA) build of torch,
# which pulls in 1.5GB+ of Nvidia CUDA libraries that this app never uses
# (embeddings run on CPU) - that's what was causing the pip read-timeout
# during `docker compose up --build`. Installing the CPU wheel first means
# torch is already satisfied by the time requirements.txt is processed, so
# pip skips the GPU build entirely.
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
