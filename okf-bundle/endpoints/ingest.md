---
type: API Endpoint
title: "POST /ingest"
description: Triggers a full rebuild of the vector index from the experts CSV. Must be run once before /search can return results.
timestamp: 2026-04-26
---

# `POST /ingest`

Defined in `app/routers/ingest.py`. No request body. Runs the
[ingestion pipeline](/processes/ingestion-pipeline.md) end to end: load the
[experts dataset](/data/experts-dataset.md), embed every profile with the
[embedding model](/components/embedding-model.md), and replace the
[vector store](/components/vector-store.md)'s collection.

## Response

```json
{ "status": "ok", "experts_indexed": 50 }
```

## Errors

- **`400`** — the source CSV at
  [`settings.data_path`](/config/settings.md) doesn't exist
  (`FileNotFoundError` from the pipeline).
- **`500`** — any other failure during ingestion; the exception is logged
  server-side (`logger.exception`) and the client gets a generic "Ingestion
  failed. Check server logs." message, not the underlying error detail.

## Idempotency

Safe to call repeatedly — each call is a full rebuild (drop + recreate the
collection), not an incremental add, so re-running it after the dataset
changes fully replaces the index rather than merging with it. There is
currently no way to ingest a subset or a single new expert.
