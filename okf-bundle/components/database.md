---
type: System Component
title: Database
description: Async SQLite via SQLAlchemy, holding per-turn conversation history (messages) and rolling summaries (conversation_summaries).
timestamp: 2026-04-26
---

# Database

`app/database.py` sets up an async SQLAlchemy engine over SQLite
(`sqlite+aiosqlite:///{settings.sqlite_db_path}`, default
`./data/conversations.db` — see [Settings](/config/settings.md)) and exposes
`get_db()`, an async generator dependency that yields one `AsyncSession` per
request. Every part of the app that touches the database goes through this
dependency — no module opens a session manually. Tables are created via
`Base.metadata.create_all` in `app/main.py`'s `lifespan` hook on startup.

## Tables (`app/models.py`)

**`messages`** — one row per conversation turn.
- `id` (PK, autoincrement) — ordering within a conversation relies on this
  being monotonic, not on `created_at`.
- `conversation_id` (indexed) — groups turns; supplied by the client, not
  generated server-side.
- `role` — `"user"` or `"assistant"`.
- `content` — raw text for user turns; for assistant turns, a JSON-serialized
  array of the search results returned that turn.
- `created_at`.

**`conversation_summaries`** — at most one row per conversation.
- `conversation_id` (PK).
- `summary` — the LLM-generated rolling summary text.
- `summarized_up_to` — the `id` of the oldest `messages` row *not* covered by
  this summary (i.e. the boundary between "summarized" and "not yet
  summarized" history).
- `updated_at`.

## Consumer

[Conversation-context](/processes/conversation-context.md) is the only
process that reads or writes these tables — it appends every user and
assistant turn to `messages`, and maintains `conversation_summaries` once a
conversation crosses [`settings.summarize_threshold`](/config/settings.md).
