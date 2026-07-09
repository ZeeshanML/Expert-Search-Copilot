---
type: API Endpoint
title: "POST /search"
description: Natural-language expert search; ranked matches with LLM-generated match reasons, with optional multi-turn conversation context.
timestamp: 2026-07-09
---

# `POST /search`

Defined in `app/routers/search.py`. The main entry point of the service.

## Request

```json
{
  "query": "Find an ML engineer who has built vector search APIs in Python",
  "conversation_id": "c4"
}
```

- `query` (required, non-empty).
- `conversation_id` (optional) — when present, this turn is treated as part
  of an ongoing multi-turn conversation; see
  [conversation-context](/processes/conversation-context.md). Two requests
  must share the same `conversation_id` to be linked — the server never
  infers linkage from anything else.

## What happens

1. If `conversation_id` is set, build rewritten-query context from prior
   turns, *then* record this turn's user message — see
   [conversation-context](/processes/conversation-context.md) for why that
   order matters (there was a real bug here around whose fix is dated
   2026-07-09).
2. Run the [search pipeline](/processes/search-pipeline.md) against the
   effective query (rewritten, if a rewrite happened; otherwise the
   original).
3. If `conversation_id` is set, record the assistant turn (results,
   JSON-serialized) to the [database](/components/database.md).

## Response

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
  "conversation_id": "c4",
  "rewritten_query": null
}
```

- `results` — see [search-pipeline](/processes/search-pipeline.md) for how
  these are produced and ranked.
- `conversation_id` — echoes the request value (`null` if not provided).
- `rewritten_query` — the standalone query the
  [LLM](/components/llm.md) produced from conversation context, or `null`
  if no `conversation_id` was given, this was the first turn, or the
  rewrite came back identical to the original query.

## Errors

- **`503`** — the [vector store](/components/vector-store.md) is empty
  (no [`POST /ingest`](/endpoints/ingest.md) has run yet).
- **`500`** — any other search failure; logged server-side, generic message
  to the client.
