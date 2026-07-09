---
type: Process
title: Ingestion Pipeline
description: Flattens every expert profile into one text block, embeds it, and does a full rebuild of the vector store — never incremental.
timestamp: 2026-04-26
---

# Ingestion Pipeline

Implemented in `app/services/ingestion.py`, triggered by
[`POST /ingest`](/endpoints/ingest.md). Always a **full rebuild** — there is
no incremental/diff-based ingest path.

## Steps

1. **Load** — read every row of the [experts dataset](/data/experts-dataset.md)
   from [`settings.data_path`](/config/settings.md) via `csv.DictReader`.
   Raises `FileNotFoundError` if the file is missing (surfaced by
   [`POST /ingest`](/endpoints/ingest.md) as a `400`).
2. **Flatten** — each expert dict is turned into one text block:
   ```
   Name: {name}
   Title: {title} at {company}
   Location: {location}
   Industry: {industry}
   Experience: {years_experience} years
   Skills: {skills}
   Bio: {bio}
   ```
   Skills are rendered `;`-joined-then-`, `-joined (i.e. the CSV's `;`
   delimiter is replaced with `, ` for the embedding text). No chunking —
   profiles are short (~150 words) and self-contained, so each expert is one
   embeddable unit.
3. **Embed** — all flattened texts are embedded in one batch
   (`batch_size=16`, `normalize_embeddings=True`) by the
   [embedding model](/components/embedding-model.md).
4. **Replace the collection** — the existing `"experts"` collection in the
   [vector store](/components/vector-store.md) is dropped (errors from a
   missing collection are swallowed) and recreated, then every expert is
   `upsert`ed in a single call: id, embedding, the flattened text as
   `document`, and the full expert record as `metadata`.

## Concurrency

Steps 1-4 are synchronous and CPU/IO-bound (`_rebuild_sync`). The async
entry point `rebuild()` wraps the whole thing in `asyncio.to_thread(...)` so
a rebuild doesn't block the event loop that's serving concurrent
`/search` and `/health` requests — but note this means a rebuild triggered
mid-traffic can race with in-flight searches against the collection being
dropped and recreated; there's no locking around it.

## Result

Returns the count of experts indexed, surfaced by
[`POST /ingest`](/endpoints/ingest.md) as `experts_indexed`, and used by
[`GET /health`](/endpoints/health.md) indirectly (readiness = collection
count > 0).
