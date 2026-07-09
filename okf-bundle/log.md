## 2026-07-09

Initial bundle authored from source (no pre-existing docs to convert beyond
`README.md`, which was used as a cross-check, not a source of truth). Twelve
concepts: three API endpoints, four components (embedding model, LLM, vector
store, database), three processes (ingestion, search, conversation-context),
one dataset, one configuration concept.

While writing `processes/conversation-context.md`, traced the actual call
order in `app/routers/search.py` rather than trusting `conversation.py`'s
docstring. Confirmed the router now calls `build_context_and_rewrite` before
`append_message` for the current turn — this is the fixed behavior as of
today. The uncommitted working-tree diff in `app/routers/search.py` moves
`append_message` from before the rewrite call to after it; prior to that fix,
`build_context_and_rewrite`'s `total == 0` guard (meant to detect "first turn,
skip rewrite") was dead code, because the current turn's own message had
already been counted by the time the check ran. Documented in
`processes/conversation-context.md`.

Ran the Stage 4 fresh-agent test (agent given only `okf-bundle/`, source
forbidden) with three questions spanning single-concept, 2-3 linked
concepts, and a stateful trace across 3+ files. Two inaccuracies surfaced
and were fixed:

- `processes/conversation-context.md` originally claimed the rolling summary
  is recomputed only "occasionally," implying stable windows across turns.
  The agent hand-traced the actual mechanics (2 messages appended per turn,
  fixed window of 4) and correctly derived that the summarization boundary
  advances every turn once the conversation passes the threshold — so
  re-summarization actually fires on nearly every post-threshold turn, not
  occasionally. Reworded to state the real cadence explicitly.
- `processes/search-pipeline.md` documented "no re-ranking, no cutoff" and
  the unfiltered fallback, but never stated the implication: once the vector
  store is non-empty, a true `200` with `results: []` shouldn't be possible.
  The agent flagged this as an internal inconsistency it couldn't resolve
  from the bundle alone. Verified against `app/services/search.py` (`k =
  min(top_k, collection.count())`, raises before querying if `k == 0`) and
  added an explicit paragraph closing the gap.

Both were genuine bundle-accuracy issues, not test artifacts — confirmed
against source before fixing, per the skill's "don't rationalize the
disagreement away" guidance.
