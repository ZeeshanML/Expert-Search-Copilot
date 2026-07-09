---
okf_version: 0.1
---

# Expert Search Copilot — Knowledge Bundle

A FastAPI backend for semantic expert search: hybrid vector + metadata search
over expert profiles via natural language, with multi-turn conversation
support. This bundle documents the running system, not just its code layout —
start here and walk down into the directory that matches what you're looking
for.

## Map

- [`endpoints/`](/endpoints/index.md) — the three HTTP routes the service
  exposes (`/health`, `/ingest`, `/search`) and their request/response
  contracts.
- [`components/`](/components/index.md) — the models, stores, and external
  services the app depends on: the embedding model, the LLM, the vector
  store, and the relational database.
- [`processes/`](/processes/index.md) — the multi-step flows that tie
  components together: ingestion, hybrid search/retrieval, and multi-turn
  conversation context management.
- [`data/`](/data/index.md) — the data asset the system reads.
- [`config/`](/config/index.md) — the single cross-cutting settings concept,
  linked from everything that reads a tunable.

## How to read this bundle

Endpoints are the entry points — start there if you're asking "what can I
call and what do I get back." Processes are where the interesting behavior
lives — start there if you're asking "how does this actually work end to
end" (e.g. why a filtered search can silently fall back to unfiltered, or
when a conversation's context gets summarized instead of passed raw).
Components and config are the leaves most other concepts link into.

See [`log.md`](/log.md) for a dated history of what changed in the system
and in this bundle's understanding of it.
