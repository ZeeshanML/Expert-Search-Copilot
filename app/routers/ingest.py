import logging

from fastapi import APIRouter, HTTPException, Request, status

from app.schemas import IngestResponse
from app.services.ingestion import rebuild

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/ingest", response_model=IngestResponse)
async def ingest(request: Request) -> IngestResponse:
    model = request.app.state.embedding_model
    chroma_client = request.app.state.chroma_client

    try:
        count = await rebuild(model, chroma_client)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Ingestion failed")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Ingestion failed. Check server logs.") from exc

    return IngestResponse(status="ok", experts_indexed=count)
