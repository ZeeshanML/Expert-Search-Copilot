---
type: System Component
title: Vector Store
description: ChromaDB persistent client holding one embedded document per expert, queried with cosine similarity and optional metadata filters.
timestamp: 2026-04-26
---

# Vector Store

A `chromadb.PersistentClient` rooted at
[`settings.chroma_persist_path`](/config/settings.md) (`./data/chroma` by
default), created once in `app/main.py`'s `lifespan` hook and stashed on
`app.state.chroma_client`. Chosen for file-based persistence with no separate
server process and native metadata filtering via `where` clauses.

All experts live in a single collection, `"experts"` (`COLLECTION_NAME` in
`app/services/ingestion.py`), created with `metadata={"hnsw:space": "cosine"}`
— cosine similarity, which is why both call sites that embed text request
`normalize_embeddings=True` from the
[embedding model](/components/embedding-model.md).

## Documents

Each Chroma record corresponds to one expert row from the
[experts dataset](/data/experts-dataset.md):
- `id` — the expert's `id` (e.g. `E004`).
- `embedding` — the flattened profile text, embedded by the
  [embedding model](/components/embedding-model.md).
- `document` — the flattened profile text itself.
- `metadata` — the full expert record as a flat dict (`name`, `title`,
  `company`, `location`, `industry`, `years_experience` as `int`, `skills` as
  a `;`-joined string, `bio`).

## Full rebuild only

The collection is dropped (`delete_collection`, exceptions swallowed) and
recreated on every [ingestion run](/processes/ingestion-pipeline.md) — there
is no incremental upsert-by-diff; `POST /ingest` always re-embeds and
re-indexes every row in the dataset.

## Readiness signal

[`GET /health`](/endpoints/health.md) reports `vector_store: "ready"` when
`get_collection("experts").count() > 0`, and `"not_ingested"` if the
collection doesn't exist yet or is empty (any exception from
`get_collection` is treated as "not ready").
