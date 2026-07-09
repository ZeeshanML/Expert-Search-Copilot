---
type: Dataset
title: Experts Dataset
description: The CSV of 50 expert profiles at data/experts.csv that the vector index is built from.
resource: data/experts.csv
timestamp: 2026-04-26
---

# Experts Dataset

A CSV file at [`settings.data_path`](/config/settings.md) (`data/experts.csv`
by default) — the sole source of truth for what's searchable. It is read
fresh from disk on every [ingestion run](/processes/ingestion-pipeline.md);
nothing else in the app writes to it.

## Schema

One row per expert:

| column | example |
|---|---|
| `id` | `E001` |
| `name` | `Aisha Khan` |
| `title` | `Regulatory Affairs Manager` |
| `company` | `PharmaNova` |
| `location` | `Riyadh Saudi Arabia` |
| `industry` | `Pharmaceuticals` |
| `years_experience` | `9` |
| `skills` | `regulatory affairs;GCC regulations;drug approvals;quality systems` (`;`-delimited) |
| `bio` | free text, ~1-2 sentences |

`location` is free text, not a normalized country/city code — this is why
[filter extraction](/components/llm.md) treats location as a substring
`$contains` match rather than an exact match (see
[search-pipeline](/processes/search-pipeline.md)). `industry` values are
drawn from a fixed list the LLM is prompted with (Pharmaceuticals,
Healthcare, FinTech, Technology, ... — see `extract_filters` in
[LLM](/components/llm.md)), so it's matched with `$eq`.

## Size

50 expert rows as of the last ingest this bundle was written against — small
enough that the whole dataset is re-embedded on every ingest with no
incremental-update path (see
[ingestion pipeline](/processes/ingestion-pipeline.md)).
