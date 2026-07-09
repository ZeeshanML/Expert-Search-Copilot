# Components

The models, storage systems, and external services the app depends on. Each
is its own concept because more than one process depends on it — that's
exactly what the cross-links in each file are meant to surface.

- [`embedding-model.md`](/components/embedding-model.md) (Model) —
  `BAAI/bge-m3`, loaded once at startup, used by both ingestion and search.
- [`llm.md`](/components/llm.md) (Model) — Groq-hosted chat model via
  LangChain, used for query rewriting, filter extraction, match-reason
  generation, and conversation summarization.
- [`vector-store.md`](/components/vector-store.md) (System Component) —
  ChromaDB, persisted locally, holds one embedded document per expert.
- [`database.md`](/components/database.md) (System Component) — SQLite via
  async SQLAlchemy, holds per-turn conversation history and rolling
  summaries.
