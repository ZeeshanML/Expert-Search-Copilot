---
type: API Endpoint
title: "GET /health"
description: Reports readiness of the vector store and embedding model without performing any search or ingestion work.
timestamp: 2026-04-26
---

# `GET /health`

Defined in `app/routers/health.py`. No request body.

## Response

```json
{
  "status": "ok",
  "vector_store": "ready",
  "embedding_model": "loaded"
}
```

- `status` — always `"ok"` if the process is up and serving; this endpoint
  cannot itself fail.
- `vector_store` — `"ready"` if the
  [vector store](/components/vector-store.md)'s `"experts"` collection
  exists and has `count() > 0`; `"not_ingested"` otherwise (including if the
  collection doesn't exist yet, i.e. before the first
  [`POST /ingest`](/endpoints/ingest.md)).
- `embedding_model` — `"loaded"` if
  `app.state.embedding_model is not None`. Since the
  [embedding model](/components/embedding-model.md) is loaded synchronously
  in the `lifespan` startup hook before the app accepts traffic, this is
  effectively always `"loaded"` once a request can reach this handler at
  all — it does not perform a live model health check.

Neither field reflects the [database](/components/database.md)'s health;
there's no check for SQLite connectivity here.
