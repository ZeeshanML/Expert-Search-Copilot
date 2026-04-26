from fastapi import APIRouter, Request

from app.schemas import HealthResponse
from app.services.ingestion import is_index_ready

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    return HealthResponse(
        status="ok",
        vector_store="ready" if is_index_ready(request.app.state.chroma_client) else "not_ingested",
        embedding_model="loaded" if request.app.state.embedding_model is not None else "not_loaded",
    )
