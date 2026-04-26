# Expert Search Copilot

A FastAPI backend for semantic expert search using natural language queries, hybrid vector + metadata search, and multi-turn conversation context.

---

## Setup

**Prerequisites:** Python 3.11+, [uv](https://docs.astral.sh/uv/getting-started/installation/)

```bash
git clone <repo-url>
cd expert-search-copilot
uv sync
cp .env.example .env
# Add your GROQ_API_KEY to .env
```

> First startup downloads the `BAAI/bge-m3` embedding model (~570 MB) to `~/.cache/huggingface/`. Subsequent starts are fast.

## Run

**Development:**
```bash
uv run fastapi dev app/main.py
```

**Production:**
```bash
uv run fastapi run app/main.py
```

Server runs at `http://localhost:8000`. Docs at `http://localhost:8000/docs`.

---

## API Reference

### `GET /health`
```bash
curl http://localhost:8000/health
```
```json
{
  "status": "ok",
  "vector_store": "not_ingested",
  "embedding_model": "loaded"
}
```

### `POST /ingest`
Build the vector index from `data/experts.csv`. Run this once before searching.
```bash
curl -X POST http://localhost:8000/ingest
```
```json
{ "status": "ok", "experts_indexed": 50 }
```

### `POST /search`
Search for experts using a natural language query.

```bash
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "Find an ML engineer who has built vector search APIs in Python"}'
```

```json
{
  "results": [
    {
      "id": "E004",
      "name": "Michael Chen",
      "title": "Machine Learning Engineer",
      "company": "OrbitAI",
      "location": "Berlin Germany",
      "industry": "Technology",
      "years_experience": 6,
      "skills": ["nlp", "vector search", "python", "fastapi"],
      "match_reason": "Michael built semantic search APIs and NLP retrieval systems in Python, directly matching your need for an ML engineer with vector search experience."
    }
  ],
  "conversation_id": null,
  "rewritten_query": null
}
```

---

## Sample Queries

```bash
# Regulatory affairs in Saudi Arabia
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "Find regulatory affairs experts with pharmaceutical experience in Saudi Arabia", "conversation_id": "c1"}'

# GDPR / privacy in UK fintech
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "I need a privacy or GDPR compliance expert in the UK fintech space", "conversation_id": "c2"}'

# AML / KYC in banking
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "Who can help with AML and KYC compliance in banking in Saudi Arabia?", "conversation_id": "c3"}'

# ML engineer with vector search experience
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "Find an ML engineer who has built vector search APIs in Python", "conversation_id": "c4"}'

# Supply chain in the Middle East
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "Supply chain leadership in the Middle East for healthcare logistics", "conversation_id": "c5"}'

# ESG in Europe — then follow-up (same conversation_id to link turns)
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "Show me ESG reporting specialists in Europe", "conversation_id": "c6"}'

curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "Follow-up: only in Riyadh", "conversation_id": "c6"}'
```

> **Note on follow-ups:** Both turns must share the same `conversation_id` to link context.

---

## Design Notes

### Embedding Text Strategy

Each expert profile is flattened into a single text string before embedding:

```
Name: {name}
Title: {title} at {company}
Location: {location}
Industry: {industry}
Experience: {years_experience} years
Skills: {skills}
Bio: {bio}
```

This allows a query like "AML compliance expert in Saudi Arabia" to match both skills and location fields within one expert document. No chunking is applied — profiles are short (~150 words) and self-contained.

### Vector Store

**ChromaDB** with cosine similarity, persisted locally at `./data/chroma`. Chosen for file-based persistence (no separate server), native metadata filtering via `where` clauses, and zero infrastructure overhead.

### Conversation Context

Each request with a `conversation_id` uses a **buffer + summarizer** pattern:

- All turns (user queries + assistant results) are stored in **SQLite**.
- For short conversations (< 5 messages): the last 4 messages are passed as context to the LLM, which rewrites the follow-up into a standalone search query.
- For longer conversations: older messages are summarized by the LLM and stored in a `conversation_summaries` table. Context = rolling summary + last 4 raw messages.
