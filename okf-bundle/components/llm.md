---
type: Model
title: LLM
description: Groq-hosted chat model (llama-3.3-70b-versatile by default) via LangChain, used for four distinct text-generation tasks.
timestamp: 2026-04-26
---

# LLM

`app/services/llm.py` creates a single LangChain chat model via
`init_chat_model(f"groq:{settings.groq_model}", temperature=0.2)` at module
import time (not per-request), targeting
[`settings.groq_model`](/config/settings.md) — `llama-3.3-70b-versatile` by
default. All calls go through one internal helper, `_chat(system, user,
max_tokens)`, which sends a `SystemMessage` + `HumanMessage` pair and returns
the stripped response text.

If `settings.langsmith_api_key` is set, every `_chat` invocation is traced
automatically — LangSmith patches into LangChain's call machinery via the
environment variables [`main.py` sets](/config/settings.md) at startup, no
explicit tracing code needed here.

## The four tasks

1. **`rewrite_query(context, current_query)`** — turns a follow-up message
   plus conversation context into one standalone search query (≤25 words).
   Called from [conversation-context](/processes/conversation-context.md).
2. **`extract_filters(query)`** — pulls explicit `location`/`industry`
   metadata filters out of a query as JSON, instructed *not* to infer
   anything not literally stated. Called from
   [search-pipeline](/processes/search-pipeline.md).
3. **`generate_match_reasons(query, experts)`** — one explanatory sentence
   per matched expert, returned as a JSON array in input order. Called from
   [search-pipeline](/processes/search-pipeline.md).
4. **`summarize_conversation(text)`** — 2-3 sentence rolling summary of older
   conversation turns. Called from
   [conversation-context](/processes/conversation-context.md).

## Parsing failures degrade, they don't crash

`extract_filters` and `generate_match_reasons` both ask the model for JSON
(after stripping a possible ```` ```json ```` fence) and both have a fallback
if parsing fails or the shape is wrong:

- `extract_filters` returns `{}` (no filters) — search falls through to pure
  vector search.
- `generate_match_reasons` falls back to a templated one-liner built from
  each expert's `industry` and first two `skills`, so the response always has
  exactly one reason per expert even if the model misbehaves.

Neither failure raises — a malformed LLM response degrades quality, it never
surfaces as a `500`.
