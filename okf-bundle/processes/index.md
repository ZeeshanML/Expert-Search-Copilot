# Processes

The multi-step flows that tie components together. This is where most of the
"how it actually works" content in the bundle lives — the endpoint docs
describe the contract, these describe the behavior.

- [`ingestion-pipeline.md`](/processes/ingestion-pipeline.md) (Process) —
  flattening expert profiles into text, embedding them, and rebuilding the
  vector index.
- [`search-pipeline.md`](/processes/search-pipeline.md) (Process) — hybrid
  metadata-filtered + vector retrieval, including the automatic unfiltered
  fallback.
- [`conversation-context.md`](/processes/conversation-context.md) (Process)
  — the buffer+summarizer strategy for multi-turn context, and the
  query-rewrite step that turns a follow-up into a standalone search query.
