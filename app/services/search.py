import asyncio
import logging

import chromadb
from sentence_transformers import SentenceTransformer

from app.config import settings
from app.schemas import ExpertResult
from app.services import llm as llm_service
from app.services.ingestion import COLLECTION_NAME

logger = logging.getLogger(__name__)


def _build_chroma_where(filters: dict) -> dict | None:
    if not filters:
        return None
    clauses = []
    if "location" in filters:
        clauses.append({"location": {"$contains": filters["location"]}})
    if "industry" in filters:
        clauses.append({"industry": {"$eq": filters["industry"]}})
    if not clauses:
        return None
    return clauses[0] if len(clauses) == 1 else {"$and": clauses}


def _parse_skills(skills_str: str) -> list[str]:
    return [s.strip() for s in skills_str.split(";") if s.strip()]



def _embed(model: SentenceTransformer, text: str) -> list[float]:
    return model.encode(text, normalize_embeddings=True, show_progress_bar=False).tolist()


def _chroma_query(
    collection: chromadb.Collection,
    query_embedding: list[float],
    k: int,
    where: dict | None,
) -> dict:
    kwargs: dict = {
        "query_embeddings": [query_embedding],
        "n_results": k,
        "include": ["metadatas", "distances"],
    }
    if where is not None:
        kwargs["where"] = where
    return collection.query(**kwargs)



async def search(
    query: str,
    model: SentenceTransformer,
    chroma_client: chromadb.PersistentClient,
    top_k: int | None = None,
) -> list[ExpertResult]:
    k = top_k or settings.top_k
    collection = chroma_client.get_collection(COLLECTION_NAME)
    k = min(k, collection.count())

    if k == 0:
        raise RuntimeError("Vector index is empty. Call POST /ingest first.")

    filters = await llm_service.extract_filters(query)
    logger.info("Extracted filters: %s", filters)

    where_clause = _build_chroma_where(filters)

    query_embedding = await asyncio.to_thread(_embed, model, query)

    results = await asyncio.to_thread(_chroma_query, collection, query_embedding, k, where_clause)

    if not results["ids"][0] and where_clause is not None:
        logger.info("Filtered search returned 0 results — falling back to unfiltered search")
        results = await asyncio.to_thread(_chroma_query, collection, query_embedding, k, None)

    ids = results["ids"][0]
    metadatas = results["metadatas"][0]

    if not ids:
        return []

    raw_experts = [
        {
            "name": m["name"],
            "title": m["title"],
            "company": m["company"],
            "location": m["location"],
            "industry": m["industry"],
            "skills": _parse_skills(m["skills"]),
            "bio": m.get("bio", ""),
        }
        for m in metadatas
    ]

    reasons = await llm_service.generate_match_reasons(query, raw_experts)

    return [
        ExpertResult(
            id=metadatas[i]["id"],
            name=metadatas[i]["name"],
            title=metadatas[i]["title"],
            company=metadatas[i]["company"],
            location=metadatas[i]["location"],
            industry=metadatas[i]["industry"],
            years_experience=int(metadatas[i]["years_experience"]),
            skills=_parse_skills(metadatas[i]["skills"]),
            match_reason=reasons[i],
        )
        for i in range(len(ids))
    ]
