---
type: Process
title: Conversation Context Management
description: Buffer+summarizer strategy for multi-turn context, and the query-rewrite step that turns a follow-up into a standalone search query.
timestamp: 2026-07-09
---

# Conversation Context Management

Implemented in `app/services/conversation.py`, orchestrated from
[`POST /search`](/endpoints/search.md) whenever the request has a
`conversation_id`. Turns are stored in the
[database](/components/database.md)'s `messages` table; the
[LLM](/components/llm.md) both rewrites follow-ups and produces rolling
summaries.

## Per-request sequence (in the router, `app/routers/search.py`)

For a request with a `conversation_id`:

1. Call `build_context_and_rewrite(db, conversation_id, original_query)` —
   this reads history *as it stood before this turn*.
2. **Only after that returns**, append the current user turn to `messages`
   via `append_message`.
3. Run the [search pipeline](/processes/search-pipeline.md) with the
   rewritten query if one came back, else the original query.
4. Append the assistant turn (JSON-serialized results) to `messages`.

The ordering in steps 1-2 is load-bearing: `build_context_and_rewrite`
starts with `total = await count_messages(...); if total == 0: return None`
— its way of detecting "this is the first turn in the conversation, there's
nothing to rewrite against." That guard only works if the current turn's
own message hasn't been written yet when the count happens. **This was a
real bug, fixed 2026-07-09**: the append used to happen *before* the
build-and-rewrite call, which meant `total` was always ≥ 1 by the time the
guard ran, so the "skip rewrite on turn 1" path was dead code — every
first-turn query was sent through `rewrite_query` against an empty-but-off-
by-one context. The fix simply reordered the two calls in the router (see
`app/routers/search.py`); the guard logic in `conversation.py` itself never
changed.

## `build_context_and_rewrite` — buffer vs. summary

Given `total` prior messages (not counting the current turn, per the fix
above):

- **`total == 0`** → return `None` immediately (no rewrite; first turn).
- **`0 < total < settings.summarize_threshold`** (default `5`) → format the
  last [`settings.conversation_window`](/config/settings.md) messages
  (default `4`) directly as context.
- **`total >= settings.summarize_threshold`** → build context from a rolling
  summary *plus* the same last-`conversation_window` raw messages (see
  below).

Either way, the resulting `context_text` and the current query are passed to
the [LLM](/components/llm.md)'s `rewrite_query`, which returns a standalone
query. The router only treats it as a real rewrite if it differs from the
original text.

## Rolling summary (`_build_context_with_summary`)

- Take the oldest message *id* among the last `conversation_window`
  messages — call it the boundary.
- If there's no stored summary yet, or the stored summary's
  `summarized_up_to` is older than that boundary, re-summarize: fetch every
  message strictly before the boundary (`get_messages_before`), summarize
  them with the [LLM](/components/llm.md)'s `summarize_conversation`, and
  upsert the result into `conversation_summaries` with
  `summarized_up_to = boundary`.
- Otherwise reuse the existing stored summary as-is.
- Final context = `[Earlier conversation summary]\n{summary}` (if any) +
  `[Recent messages]\n{formatted last window}`.

The re-summarize check only fires work when the boundary has actually moved
(`summarized_up_to < oldest_recent_id`) — it's not an unconditional
re-summarize on every request. But in practice, under this app's current
per-turn cadence, the boundary *does* move on every turn once the
conversation is past the threshold: each turn appends exactly two messages
(user + assistant, see [database](/components/database.md)), and the recent
window is a fixed size ([`conversation_window`](/config/settings.md),
default 4), so the oldest id in that window advances by 2 every single turn.
Concretely: turn 4 summarizes messages 1-2, turn 5 re-summarizes messages
1-4, turn 6 re-summarizes messages 1-6, and so on — every post-threshold
turn triggers a fresh LLM summarization call, not just some of them. The
guard would only start skipping turns if the appending cadence changed (e.g.
a turn that writes zero or one message instead of two).

## Formatting assistant turns for the LLM

`_format_for_llm` renders user turns as-is. Assistant turns are stored as a
JSON array of full `ExpertResult` objects but are *not* replayed verbatim
into LLM context — they're collapsed to `"Returned experts: {name1}, {name2},
{name3} ..."` (first three names, `...` if there were more), keeping context
compact regardless of how many results a turn returned.
