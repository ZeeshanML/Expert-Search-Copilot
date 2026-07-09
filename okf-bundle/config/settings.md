---
type: Configuration
title: Settings
description: Pydantic-settings config object loaded once from .env at import time; every tunable in the app lives here.
timestamp: 2026-04-26
---

# Settings

`app/config.py` defines a single `Settings` (pydantic-settings `BaseSettings`)
class, instantiated once as a module-level `settings = Settings()`. Every
other module that needs a tunable imports this object — there is no
per-request or hot-reloaded config; whatever `.env` held at process start is
what the process uses for its lifetime.

## Fields

**Secrets / credentials**
- `groq_api_key` (required) — Groq API key for the [LLM](/components/llm.md).
- `hf_token` (optional) — Hugging Face token, used when downloading the
  [embedding model](/components/embedding-model.md) if it's gated/private.
- `langsmith_api_key`, `langsmith_tracing`, `langsmith_project`,
  `langsmith_endpoint` — optional LangSmith tracing config for the
  [LLM](/components/llm.md)'s calls.

**Model selection**
- `groq_model` (default `llama-3.3-70b-versatile`) — which Groq-hosted model
  the [LLM](/components/llm.md) component targets.
- `embedding_model` (default `BAAI/bge-m3`) — which SentenceTransformer model
  the [embedding model](/components/embedding-model.md) component loads.

**Retrieval**
- `top_k` (default `5`) — number of results the
  [search pipeline](/processes/search-pipeline.md) requests from the
  [vector store](/components/vector-store.md).

**Storage paths**
- `data_path` (default `data/experts.csv`) — source CSV for the
  [ingestion pipeline](/processes/ingestion-pipeline.md); see
  [experts dataset](/data/experts-dataset.md).
- `chroma_persist_path` (default `./data/chroma`) — on-disk location of the
  [vector store](/components/vector-store.md).
- `sqlite_db_path` (default `./data/conversations.db`) — on-disk location of
  the [database](/components/database.md).

**Conversation context**
- `conversation_window` (default `4`) — how many recent raw messages the
  [conversation-context process](/processes/conversation-context.md) always
  includes.
- `summarize_threshold` (default `5`) — total message count at which that
  process switches from "pass raw messages" to "pass rolling summary + raw
  window."

## How secrets reach the process environment

`app/main.py` reads `settings.groq_api_key` (and the optional HF/LangSmith
values) and writes them into `os.environ` *before* importing anything from
LangChain or LangSmith — those libraries read credentials from the process
environment, not from an app-level settings object, so this copy step has to
happen first at import time, not inside the `lifespan` hook.
