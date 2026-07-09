# Expert Search Copilot

A FastAPI backend for semantic expert search: hybrid vector + metadata search
over expert profiles via natural language, with multi-turn conversation
support. See [README.md](README.md) for the full API reference and sample
queries.

## Setup & running

Prerequisites: Python 3.11+, [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
uv sync
cp .env.example .env   # then set GROQ_API_KEY (required); HF_TOKEN, LANGSMITH_API_KEY optional
uv run fastapi dev app/main.py   # dev server at http://localhost:8000, docs at /docs
```

First startup downloads the `BAAI/bge-m3` embedding model (~570MB) to
`~/.cache/huggingface/`. The vector index is empty until `POST /ingest` is
called once against `data/experts.csv`.

There is currently no automated test suite in this repo.

## Architecture

- **`app/main.py`** — FastAPI app + lifespan hook: creates SQLite tables,
  loads the embedding model once into `app.state`, initializes the ChromaDB
  persistent client. Reads secrets from `Settings` into `os.environ` before
  anything else imports (LangChain/LangSmith pick them up from there).
- **`app/config.py`** — `Settings` (pydantic-settings), loaded from `.env`.
  All tunables (model IDs, `top_k`, conversation thresholds, storage paths)
  live here — check here before hardcoding a value elsewhere.
- **`app/database.py`, `app/models.py`** — async SQLAlchemy/SQLite. Two
  tables: `messages` (raw per-turn history) and `conversation_summaries`
  (rolling summaries for long conversations).
- **`app/schemas.py`** — Pydantic request/response models.
- **`app/routers/`** — `health.py`, `ingest.py`, `search.py`. Thin; real logic
  lives in `services/`.
- **`app/services/ingestion.py`** — flattens each expert profile into one text
  block, embeds it, upserts into the ChromaDB `experts` collection. Always a
  full rebuild, no incremental ingest.
- **`app/services/search.py`** — hybrid retrieval: LLM-extracted metadata
  filters (`location`/`industry`) + vector query, with an automatic unfiltered
  retry if the filtered query returns zero rows.
- **`app/services/conversation.py`** — buffer+summarizer strategy for
  multi-turn context: raw window below `summarize_threshold`, LLM-generated
  rolling summary above it. The current turn's message is appended *after*
  checking for prior history (fixed 2026-07-09 — it used to be appended
  before the check, which meant the "skip rewrite on turn 1" guard was dead
  code; see `okf-bundle/log.md`).
- **`app/services/llm.py`** — all Groq/LangChain calls: query rewriting,
  filter extraction, match-reason generation, conversation summarization.

## Conventions

- DB access goes through `get_db()` (async session dependency) — don't open
  sessions manually in routers.
- Settings are read once at import time (`settings = Settings()` in
  `config.py`); there's no hot-reload of `.env` mid-process.
- Noisy third-party loggers (`httpx`, `sentence_transformers`,
  `huggingface_hub`) are silenced to `WARNING` in `main.py` — keep new
  chatty dependencies consistent with that if you add any.

## Knowledge bundle (OKF)

This repo also has a companion **[Open Knowledge Format](https://github.com/GoogleCloudPlatform/knowledge-catalog/blob/main/okf/SPEC.md)
bundle** at [`okf-bundle/`](okf-bundle/) — a curated, cross-linked summary of
the architecture above, meant to be navigated rather than grepped blindly.
Prefer it for "why"/design-rationale questions ("why does search fall back to
unfiltered", "what's the buffer+summarizer strategy") before full-text
searching the source cold.

**The system has three parts:**

1. **`index.md` files (the map).** Every directory in `okf-bundle/` has one —
   start at [`okf-bundle/index.md`](okf-bundle/index.md) and walk down. Each
   entry carries a one-sentence description, so you rarely need to open a doc
   just to check if it's the right one.
2. **Frontmatter on every concept (the metadata).** Each concept `.md` opens
   with YAML: `type`, `title`, `description`, sometimes `tags`/`timestamp`/`resource`.
   `type` groups concepts by kind (`API Endpoint`, `Process`, `Model`, ...).
3. **Cross-links between concepts.** Bundle-relative **absolute** paths
   starting with `/`, e.g. `[LLM](/components/llm.md)` — resolved from the
   bundle root (`okf-bundle/`), not the filesystem root and not the current
   file's directory. A plain markdown previewer will get this wrong; resolve
   it yourself when following a link. To see the whole graph at once, open
   [`okf-bundle/viz.html`](okf-bundle/viz.html) (self-contained, works offline).

**How to use it:** root `index.md` → the subdirectory whose description fits
→ its `index.md` → the concept whose description matches. Fall back to
grepping the source only when the bundle genuinely doesn't cover it.

**Trust, but verify.** The bundle documents intent and architecture; the
source is ground truth for exact runtime behavior. It has drifted from the
code before — see the conversation-rewrite bug in
[`okf-bundle/log.md`](okf-bundle/log.md)'s 2026-07-08 entry, where the bundle
initially described the code's *intended* behavior, not what it actually did.
Cross-check anything load-bearing against the source it describes before
relying on it.

**Keeping it in sync:** when you change something the bundle documents,
update the corresponding concept file, its directory's `index.md` if the
description changed, and add an entry to `okf-bundle/log.md`.

**Tooling:** the [`codebase-to-okf`](.claude/skills/codebase-to-okf/SKILL.md)
skill documents the methodology used to hand-author this bundle from source
(including pitfalls hit while building it). Its mechanical tail end —
`python3 .claude/skills/codebase-to-okf/scripts/okf_tool.py` (`check`/`visualize`
subcommands) — validates and renders the bundle.
