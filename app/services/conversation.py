"""
LangChain-style conversation context management.

Strategy:
  - total messages < SUMMARIZE_THRESHOLD → pass last WINDOW messages directly
  - total messages >= SUMMARIZE_THRESHOLD → summarize older turns, pass
    summary + last WINDOW messages as context
"""

import json
import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import ConversationSummary, Message
from app.services import llm as llm_service

logger = logging.getLogger(__name__)


async def append_message(db: AsyncSession, conversation_id: str, role: str, content: str) -> Message:
    message = Message(conversation_id=conversation_id, role=role, content=content)
    db.add(message)
    await db.commit()
    await db.refresh(message)
    return message


async def get_recent_messages(db: AsyncSession, conversation_id: str, limit: int) -> list[Message]:
    """Return the most recent `limit` messages, oldest first."""
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.id.desc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    return result.scalars().all()[::-1]


async def count_messages(db: AsyncSession, conversation_id: str) -> int:
    stmt = select(func.count()).select_from(Message).where(Message.conversation_id == conversation_id)
    result = await db.execute(stmt)
    return result.scalar()


async def get_summary(db: AsyncSession, conversation_id: str) -> ConversationSummary | None:
    stmt = select(ConversationSummary).where(ConversationSummary.conversation_id == conversation_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def upsert_summary(db: AsyncSession, conversation_id: str, summary: str, summarized_up_to: int) -> None:
    existing = await get_summary(db, conversation_id)
    if existing:
        existing.summary = summary
        existing.summarized_up_to = summarized_up_to
    else:
        db.add(ConversationSummary(
            conversation_id=conversation_id,
            summary=summary,
            summarized_up_to=summarized_up_to,
        ))
    await db.commit()


async def get_messages_before(db: AsyncSession, conversation_id: str, before_id: int) -> list[Message]:
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id, Message.id < before_id)
        .order_by(Message.id.asc())
    )
    result = await db.execute(stmt)
    return result.scalars().all()


def _format_for_llm(messages: list[Message]) -> str:
    parts = []
    for msg in messages:
        label = "User" if msg.role == "user" else "Assistant"
        content = msg.content
        if msg.role == "assistant":
            try:
                results = json.loads(content)
                names = [r.get("name", "") for r in results[:3]]
                content = "Returned experts: " + ", ".join(names) + (" ..." if len(results) > 3 else "")
            except (json.JSONDecodeError, TypeError):
                pass
        parts.append(f"{label}: {content}")
    return "\n".join(parts)



async def build_context_and_rewrite(db: AsyncSession, conversation_id: str, current_query: str) -> str | None:
    """
    Build conversation context from history and rewrite the query.
    Returns the rewritten query, or None if there is no prior history.
    """
    total = await count_messages(db, conversation_id)
    if total == 0:
        return None

    window = settings.conversation_window
    threshold = settings.summarize_threshold
    recent = await get_recent_messages(db, conversation_id, limit=window)

    if total < threshold:
        context_text = _format_for_llm(recent)
    else:
        context_text = await _build_context_with_summary(db, conversation_id, recent)

    return await llm_service.rewrite_query(context_text, current_query)


async def _build_context_with_summary(db: AsyncSession, conversation_id: str, recent: list[Message]) -> str:
    oldest_recent_id = recent[0].id if recent else None
    existing = await get_summary(db, conversation_id)

    need_summarize = (
        existing is None
        or (oldest_recent_id is not None and existing.summarized_up_to < oldest_recent_id)
    )

    if need_summarize and oldest_recent_id is not None:
        older = await get_messages_before(db, conversation_id, before_id=oldest_recent_id)
        if older:
            summary_text = await llm_service.summarize_conversation(_format_for_llm(older))
            await upsert_summary(db, conversation_id, summary_text, summarized_up_to=oldest_recent_id)
            logger.info("[conv:%s] Summarized %d older messages", conversation_id, len(older))
        else:
            summary_text = existing.summary if existing else ""
    else:
        summary_text = existing.summary if existing else ""

    parts = []
    if summary_text:
        parts.append(f"[Earlier conversation summary]\n{summary_text}")
    parts.append(f"[Recent messages]\n{_format_for_llm(recent)}")
    return "\n\n".join(parts)
