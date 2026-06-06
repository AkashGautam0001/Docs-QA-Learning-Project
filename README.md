# Document Q&A — Production System

> Upload any PDF → automatic chunking + embedding → vector search → RAG-augmented answers with citations → streaming responses → semantic caching → RAGAS evaluation suite

## Stack
| Layer | Technology |
|---|---|
| Backend API | FastAPI + Python 3.12 |
| Vector Store | ChromaDB (persistent) |
| Embeddings | OpenAI text-embedding-3-small |
| LLM | GPT-4o-mini (streaming) |
| Semantic Cache | Redis + cosine similarity |
| Frontend | Streamlit |
| Evaluation | RAGAS (50-question suite) |
| Container | Docker + Docker Compose |
| Deploy | Railway |

## Quick Start

```bash
# 1. Clone and configure
cp .env.example .env
# Fill in OPENAI_API_KEY

# 2. Run everything
docker compose up -d

# 3. Open the app
open http://localhost:8501

# 4. API docs
open http://localhost:8000/docs

# 5. Run evaluation suite
docker compose run --rm backend python -m scripts.run_eval
```

## Project Structure

```
docqa/
├── backend/
│   ├── api/
│   │   ├── routers/          # upload, query, eval, admin
│   │   └── dependencies.py   # DI container
│   ├── core/
│   │   ├── config.py         # Pydantic settings
│   │   └── logging.py        # Structured logging
│   ├── services/
│   │   ├── ingestion/        # loader, chunker, embedder, indexer
│   │   ├── retrieval/        # searcher, reranker, pipeline
│   │   └── evaluation/       # RAGAS evaluator
│   ├── models/               # Pydantic schemas
│   ├── middleware/            # logging, CORS, rate-limit
│   └── utils/                # cost tracker, semantic cache
├── frontend/                 # Streamlit app
├── tests/
│   ├── unit/                 # chunker, embedder, cache
│   ├── integration/          # full pipeline tests
│   └── eval/                 # 50-question eval dataset
├── infra/
│   ├── docker/               # Dockerfiles
│   └── railway/              # Railway config
└── scripts/                  # run_eval, seed_db, healthcheck
```

## API Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/documents/upload` | Upload + ingest PDF |
| GET | `/documents` | List all documents |
| DELETE | `/documents/{id}` | Delete document + chunks |
| POST | `/query` | RAG query (SSE streaming) |
| GET | `/query/history` | Query history for session |
| POST | `/eval/run` | Run RAGAS evaluation |
| GET | `/eval/results` | Latest eval results |
| GET | `/admin/health` | Health check |
| GET | `/admin/stats` | System statistics |
| DELETE | `/admin/cache` | Clear semantic cache |

## Environment Variables

```bash
OPENAI_API_KEY=sk-...
REDIS_URL=redis://localhost:6379
CHROMA_PERSIST_DIR=./chroma_db
MAX_UPLOAD_SIZE_MB=50
CHUNK_SIZE=512
CHUNK_OVERLAP=64
TOP_K=5
SEMANTIC_CACHE_THRESHOLD=0.92
```

## Deployment (Railway)

```bash
# Install Railway CLI
npm install -g @railway/cli

# Login and deploy
railway login
railway init
railway up
```

## Running Evaluation

```bash
python -m scripts.run_eval --questions tests/eval/questions.json --output results/

# Output:
# ┌─────────────────────┬────────┐
# │ Metric              │ Score  │
# ├─────────────────────┼────────┤
# │ Faithfulness        │ 0.847  │
# │ Answer Relevancy    │ 0.831  │
# │ Context Precision   │ 0.789  │
# │ Context Recall      │ 0.812  │
# └─────────────────────┴────────┘
```
