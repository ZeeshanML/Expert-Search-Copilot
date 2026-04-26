import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import SearchRequest, SearchResponse
from app.services import search as search_service
from app.services.conversation import append_message, build_context_and_rewrite

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/search", response_model=SearchResponse)
async def search(request: Request, body: SearchRequest, db: AsyncSession = Depends(get_db)):
    model = request.app.state.embedding_model
    chroma_client = request.app.state.chroma_client

    original_query = body.query
    conversation_id = body.conversation_id
    rewritten_query = None

    if conversation_id:
        await append_message(db, conversation_id, "user", original_query)

    effective_query = original_query
    if conversation_id:
        rewritten = await build_context_and_rewrite(db, conversation_id, original_query)
        if rewritten and rewritten != original_query:
            rewritten_query = rewritten
            effective_query = rewritten
            logger.info("[conv:%s] Effective query: %r", conversation_id, effective_query)

    try:
        results = await search_service.search(effective_query, model, chroma_client)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Search failed for query: %r", effective_query)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Search failed. Check server logs.") from exc

    if conversation_id:
        await append_message(db, conversation_id, "assistant", json.dumps([r.model_dump() for r in results]))

    return SearchResponse(
        results=results,
        conversation_id=conversation_id,
        rewritten_query=rewritten_query,
    )
