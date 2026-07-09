---
type: Model
title: Embedding Model
description: BAAI/bge-m3 SentenceTransformer, loaded once at app startup and shared by ingestion and search.
timestamp: 2026-04-26
---

# Embedding Model

A `sentence_transformers.SentenceTransformer` instance for
[`settings.embedding_model`](/config/settings.md) — `BAAI/bge-m3` by default.
Loaded exactly once, in `app/main.py`'s `lifespan` hook, and stashed on
`app.state.embedding_model` so every request reuses the same in-memory model
rather than reloading it. First load downloads ~570MB to
`~/.cache/huggingface/`.

## Where it's used

- [Ingestion pipeline](/processes/ingestion-pipeline.md) — embeds every
  flattened expert-profile text in one batch (`batch_size=16`) during a
  rebuild.
- [Search pipeline](/processes/search-pipeline.md) — embeds the (possibly
  rewritten) user query at request time, one text at a time.

Both call sites request `normalize_embeddings=True`, which matters because
the [vector store](/components/vector-store.md) is configured for cosine
similarity — normalized vectors make cosine distance well-behaved.

## Sync model, async app

`SentenceTransformer.encode()` is a blocking, CPU-bound call. Both call sites
wrap it in `asyncio.to_thread(...)` so it runs in a worker thread instead of
blocking the event loop that serves other requests.

## Readiness signal

[`GET /health`](/endpoints/health.md) reports `embedding_model: "loaded"`
whenever `app.state.embedding_model is not None` — since it's set
synchronously in `lifespan` before the app starts serving, this is
effectively always `"loaded"` once the server is up; it's not a live
liveness check.
