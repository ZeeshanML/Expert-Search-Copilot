import asyncio
import csv
import logging
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

from app.config import settings

logger = logging.getLogger(__name__)

COLLECTION_NAME = "experts"



def _build_text(expert: dict) -> str:
    skills = expert["skills"].replace(";", ", ")
    return (
        f"Name: {expert['name']}\n"
        f"Title: {expert['title']} at {expert['company']}\n"
        f"Location: {expert['location']}\n"
        f"Industry: {expert['industry']}\n"
        f"Experience: {expert['years_experience']} years\n"
        f"Skills: {skills}\n"
        f"Bio: {expert['bio']}"
    )


def _load_experts(data_path: str) -> list[dict]:
    path = Path(data_path)
    if not path.exists():
        raise FileNotFoundError(f"Data file not found: {path}")
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def get_chroma_collection(client: chromadb.PersistentClient) -> chromadb.Collection:
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def is_index_ready(chroma_client: chromadb.PersistentClient) -> bool:
    try:
        return chroma_client.get_collection(COLLECTION_NAME).count() > 0
    except Exception:
        return False


def _rebuild_sync(model: SentenceTransformer, chroma_client: chromadb.PersistentClient) -> int:
    experts = _load_experts(settings.data_path)
    texts = [_build_text(e) for e in experts]
    ids = [e["id"] for e in experts]

    logger.info("Embedding %d expert profiles with %s ...", len(experts), settings.embedding_model)
    embeddings = model.encode(texts, batch_size=16, show_progress_bar=False, normalize_embeddings=True)

    metadatas = [
        {
            "id": e["id"],
            "name": e["name"],
            "title": e["title"],
            "company": e["company"],
            "location": e["location"],
            "industry": e["industry"],
            "years_experience": int(e["years_experience"]),
            "skills": e["skills"],
            "bio": e["bio"],
        }
        for e in experts
    ]

    try:
        chroma_client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass

    collection = get_chroma_collection(chroma_client)
    collection.upsert(ids=ids, embeddings=embeddings.tolist(), documents=texts, metadatas=metadatas)

    logger.info("Indexed %d experts into ChromaDB collection '%s'", len(experts), COLLECTION_NAME)
    return len(experts)



async def rebuild(model: SentenceTransformer, chroma_client: chromadb.PersistentClient) -> int:
    """Rebuild the vector index from scratch. Offloads CPU/sync work to a thread pool."""
    return await asyncio.to_thread(_rebuild_sync, model, chroma_client)
