---
type: Process
title: Search Pipeline
description: Hybrid LLM-extracted metadata filters plus vector query, with an automatic unfiltered retry if the filtered query returns zero rows.
timestamp: 2026-04-26
---

# Search Pipeline

Implemented in `app/services/search.py`'s `search()`, called from
[`POST /search`](/endpoints/search.md) with the *effective* query — the
original query, or the rewritten standalone query if
[conversation-context](/processes/conversation-context.md) produced one.

## Steps

1. **Resolve `k`** — `min(top_k or settings.top_k, collection.count())`
   against the [vector store](/components/vector-store.md). If the
   collection is empty, raises `RuntimeError("Vector index is empty. Call
   POST /ingest first.")`, which [`POST /search`](/endpoints/search.md)
   turns into a `503`.
2. **Extract filters** — the query text is sent to the
   [LLM](/components/llm.md)'s `extract_filters`, which returns a dict with
   optional `location`/`industry` keys, extracted only from what's *explicitly*
   stated in the query (not inferred).
3. **Build the Chroma `where` clause** — `location` becomes a
   `{"$contains": ...}` substring match (because
   [location values are free text](/data/experts-dataset.md), not
   normalized); `industry` becomes an exact `{"$eq": ...}` match (drawn from
   a fixed enum the LLM is prompted with). Both present → `{"$and": [...]}`.
   No filters → `where=None`.
4. **Embed the query** — via the
   [embedding model](/components/embedding-model.md), `normalize_embeddings=True`.
5. **Query Chroma** — `n_results=k`, with the `where` clause if any,
   `include=["metadatas", "distances"]`.
6. **Unfiltered fallback** — if the filtered query returned zero ids *and* a
   `where` clause was applied, the same query is re-run with `where=None`.
   This is the one retry in the pipeline — a filter mismatch (e.g. the LLM
   extracted `industry: "Finance"` but the dataset uses `"FinTech"`) doesn't
   dead-end the search, it silently degrades to pure vector search.
7. **Generate match reasons** — the surviving results' metadata is passed to
   the [LLM](/components/llm.md)'s `generate_match_reasons`, one sentence
   per expert, same order.
8. **Assemble `ExpertResult`s** — combines Chroma metadata (parsing `skills`
   back from its `;`-delimited string into a list) with the generated
   match reasons.

## What it doesn't do

There's no re-ranking step and no distance-based cutoff — every one of the
`k` nearest neighbors returned by Chroma is included in the response, even a
poor match, as long as `k` rows exist in the collection.

One consequence worth stating explicitly: once the
[vector store](/components/vector-store.md) is non-empty, a genuine `200`
response with `results: []` should not happen. `k` is computed as
`min(top_k, collection.count())` and the pipeline already raises before
querying if that's `0` (see step 1, surfaced as a `503`). For any `k >= 1`,
an unfiltered Chroma query always returns up to `k` nearest neighbors
regardless of how irrelevant they are — there's no relevance threshold that
could drop a result to zero. The one path that *can* legitimately return zero
ids is the initial filtered query in step 5, and step 6 exists specifically
to catch that case and retry unfiltered. So an empty `results` list from a
`200` response would point to a bug (e.g. the fallback not firing) rather
than an expected "no matches" outcome — this app doesn't have a real
"no relevant experts found" concept, only "index not built yet" (`503`) vs.
"here are the k nearest, whatever they are."
