# Document Intelligence Service

An AI-powered backend that lets a healthcare organisation upload, classify, and
semantically search clinical documents (lab reports, prescriptions, discharge
summaries, etc.) — instead of relying on plain keyword matching.

Built for the Bitcot Technologies Python Backend Developer (AI) assessment.

## What it does

1. Upload a document → the API automatically generates an embedding, an
   AI (or rule-based fallback) summary, and a category.
2. Search by meaning, not just keywords — e.g. "high blood sugar" will match
   a document that says "diabetes" even without the exact word.
3. Find documents related to a given document.
4. Standard CRUD + pagination for document management.
5. A health endpoint reporting the status of the DB, vector store, and AI service.

## Tech stack

| Concern | Choice | Why |
|---|---|---|
| API framework | FastAPI | Async-friendly, automatic OpenAPI docs, strong typing via Pydantic |
| ORM | SQLAlchemy | Standard, works with SQLite locally and Postgres in prod with no code change |
| Database | SQLite (dev) / PostgreSQL-ready | SQLite needs zero setup for local dev and grading; swapping `DATABASE_URL` moves to Postgres |
| Embeddings | sentence-transformers (`all-MiniLM-L6-v2`) | Runs locally on CPU, no API key/cost, fast enough (384-dim) |
| Vector store | ChromaDB (embedded/persistent) | Zero external infra, good enough for the assessment; swappable for FAISS/pgvector at scale |
| Containerisation | Docker + docker-compose | One-command run, matches the assessment requirement |
| Testing | pytest + FastAPI TestClient | Unit, API, and integration tests without a live server |

## Project setup

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # optional, defaults work out of the box
uvicorn app.main:app --reload
```

The API is now at `http://127.0.0.1:8000`. Interactive docs (Swagger) at
`http://127.0.0.1:8000/docs`.

The first request that triggers embedding generation will download the
`all-MiniLM-L6-v2` model (~80MB) from Hugging Face — needs internet access
once, then it's cached locally.

To load sample data for a demo:
```bash
python seed_data.py
```

**Enabling real AI summaries/categorization (optional):** by default
(no `.env`, or an `.env` with `AI_PROVIDER_API_KEY` left blank) the app
runs entirely on the local rule-based fallback — no external calls are
made. To use real AI-generated summaries/categories instead, set a real
Anthropic API key:
```bash
# in .env
AI_PROVIDER_API_KEY=sk-ant-...
AI_MODEL_NAME=claude-haiku-4-5   # optional, this is the default
```
`GET /health` will report `"ai_service": "up"` instead of `"fallback_only"`
once a key is configured.

### Running with Docker

```bash
docker compose up --build
```
This builds the image, installs dependencies, and starts the API on port 8000
with the SQLite DB and Chroma store persisted to a local `./data` folder.

### Running tests

```bash
pytest tests/ -v
```
14 tests covering CRUD, validation/error cases, search, related documents,
health check, and one end-to-end integration test.

## Folder structure

```
app/
  main.py                 FastAPI app setup, middleware, global error handler
  config.py                Environment-based settings
  database.py                SQLAlchemy engine/session
  models.py                   Document ORM model
  schemas.py                   Pydantic request/response schemas
  exceptions.py                 Custom exception types
  logging_config.py              Structured logging setup
  routers/                        API layer - HTTP concerns only
    documents.py
    search.py
    health.py
  services/                        Business logic layer
    document_service.py              Upload orchestration, AI pipeline trigger
    ai_service.py                     Summary/category generation + fallback
    embedding_service.py               Embedding generation + Chroma access
    search_service.py                   Semantic search + related-docs logic
  repositories/
    document_repository.py               Raw DB queries, no business logic
tests/                                     Unit, API, and integration tests
sample_data/sample_documents.json           8 sample clinical documents
postman/collection.json                      Postman collection for all endpoints
architecture.svg                              Architecture diagram
Dockerfile, docker-compose.yml
```

## API reference

Full interactive docs at `/docs`. Summary:

| Method | Endpoint | Description |
|---|---|---|
| POST | `/documents` | Upload a document (triggers AI pipeline) |
| GET | `/documents/{id}` | Get a document by ID |
| PUT | `/documents/{id}` | Update title/category/description |
| DELETE | `/documents/{id}` | Delete a document (and its embedding) |
| GET | `/documents?page=&page_size=` | List documents, paginated |
| POST | `/documents/search` | Semantic search, returns top 5 with scores + explanations |
| GET | `/documents/{id}/related` | Find documents related to a given one |
| GET | `/health` | DB / AI / vector DB status + uptime |

### Example: semantic search

```json
POST /documents/search
{
  "query": "Patient diagnosed with diabetes and hypertension"
}
```
```json
{
  "query": "Patient diagnosed with diabetes and hypertension",
  "results": [
    {
      "document_id": "...",
      "title": "Patient Report - Ramesh Kumar",
      "category": "Lab Report",
      "similarity_score": 0.87,
      "explanation": "This document has a strong semantic match in the 'Lab Report' category to the query (score 0.87)."
    }
  ]
}
```

## Design decisions

- **AI pipeline runs synchronously on upload** for this assessment, so the
  response already includes the generated summary/category. In production
  this would move to a background worker (Celery/RQ + a message queue) so
  uploads don't block on embedding generation — see Scaling below.
- **Real AI provider: Anthropic's Claude API** (`app/services/ai_service.py`).
  When `AI_PROVIDER_API_KEY` is set, document summary + category are
  generated by a real LLM call (`client.messages.create()`), constrained
  to return strict JSON matching the same category taxonomy the fallback
  uses, so AI and fallback outputs are never inconsistent with each other.
  The call uses an explicit timeout (`AI_TIMEOUT_SECONDS`, passed directly
  to the Anthropic client) and is retried (`AI_MAX_RETRIES`) on timeout,
  rate-limit, and connection errors specifically — not a blanket catch-all,
  so a bug in our own parsing code doesn't get silently retried.
- **Rule-based fallback is always available.** If no AI provider key is
  configured (the default — `.env.example` ships blank, so cloning the repo
  and running it/the tests never contacts any external service) or the AI
  call fails/times out after retries, the app falls back to keyword-based
  categorization and an extractive summary, so the API never hard-fails
  because of a third-party outage. This was an explicit requirement.
- **Chroma over FAISS** for this submission — Chroma persists to disk with
  almost no setup, which matters more for a 24-hour assessment than raw
  FAISS performance. The embedding_service module is isolated specifically
  so this can be swapped later without touching the rest of the app.
- **Soft duplicate check by title** rather than content hashing, since two
  clinical documents could legitimately have identical content but different
  titles/patients — title collision is a more meaningful "duplicate" signal
  here. Noted as a limitation below since real dedup would want fuzzier logic.

## Assumptions

- No authentication/authorization layer was implemented — out of scope for
  this assessment, but a real deployment would need it before handling real
  patient data (this is a compliance requirement, not just a nice-to-have,
  given HIPAA-type constraints on clinical documents).
- Documents are plain text at the API boundary — file upload/OCR (PDF, scanned
  images) is out of scope; content is assumed to already be extracted text.
- A single AI provider (Anthropic) is used for summary/category generation.
  No live key is required to run or test this project — without one, the
  app runs entirely on the rule-based fallback, which is also what the
  automated test suite exercises by default (tests never make real network
  calls; the AI code path itself is covered separately via mocks in
  `tests/test_ai_service.py`).

## Limitations

- No background job queue — AI processing blocks the upload request.
- No authentication.
- No file upload endpoint (text content only).
- Duplicate detection is title-based only, not content-similarity-based.
- Search/related-document explanations are still templated based on
  similarity score/category, not LLM-generated — only summary/category
  generation goes through the real AI provider currently. Routing
  explanations through the AI provider too is a natural next step (see
  Future improvements).

## Future improvements

- Move AI processing to a background worker with a `PENDING → PROCESSING →
  PROCESSED/FAILED` status the client can poll or receive via webhook.
- Add authentication (JWT) and per-user document scoping.
- Add file upload with OCR for scanned documents.
- Replace templated search/related-document explanations with an
  LLM-generated one-liner, using the same Anthropic client already wired
  up for summary/category generation.
- Add rate limiting and request size limits ahead of a public deployment.

## Scaling to 1,000,000 documents / 100 concurrent users / 5,000 uploads per day

**Keeping search under 2 seconds:**
Vector search itself (ANN via HNSW, which Chroma also uses internally) scales
sub-linearly and stays well under 2s at 1M vectors on its own. The main risk
at scale is running embedding generation and the vector query on the same
process as the API. The fix is to (a) move embedding generation to a
background worker so it's off the request path entirely for uploads, and
(b) run the vector DB as its own service (e.g. a dedicated Qdrant/Milvus/
pgvector deployment) so search queries aren't competing with write load or
other API traffic for the same process's resources. Read replicas / sharded
collections by category can further parallelize search if needed.

**Updating embeddings:**
Only re-embed when `content` actually changes (not on every metadata
update) — the current `update_document` flow already re-upserts only
because title/category changed the metadata payload, but content-only
re-embedding is the important case to guard. In production, this would be
an async job triggered by a content-diff check.

**Maintaining vector indexes:**
HNSW-style indexes degrade with excessive deletes/updates over time. A
production setup would periodically (e.g. nightly, off-peak) run a compaction/
rebuild job rather than relying purely on incremental upsert/delete, and would
track index-fragmentation-triggered rebuild thresholds.

**Avoiding duplicate embeddings:**
Content hashing (e.g. SHA-256 of normalized document text) before generating
an embedding — if a hash already exists, skip re-embedding and either reject
the upload as a duplicate or link it to the existing embedding. Also avoids
wasting AI/embedding compute cost on identical content across uploads.

**Reducing AI API costs:**
- Cache embeddings/summaries by content hash so identical or near-identical
  documents (a common case with clinical templates) aren't billed twice.
- Batch embedding requests instead of one call per document where the
  provider supports it.
- Use a smaller/local embedding model (as this submission does) instead of
  a paid embedding API for the bulk of traffic, reserving paid LLM calls only
  for the summary/categorization step where quality matters more.
- Set aggressive timeouts + circuit breakers (already implemented via the
  retry/fallback logic) so a slow provider doesn't cascade into wasted
  compute waiting on it across thousands of daily uploads.
