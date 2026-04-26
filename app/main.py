import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from app.config import settings


os.environ["GROQ_API_KEY"] = settings.groq_api_key
if settings.hf_token:
    os.environ["HF_TOKEN"] = settings.hf_token

if settings.langsmith_api_key:
    os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
    os.environ["LANGSMITH_TRACING"] = settings.langsmith_tracing
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
    os.environ["LANGSMITH_ENDPOINT"] = settings.langsmith_endpoint

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import chromadb
from fastapi import FastAPI
from sentence_transformers import SentenceTransformer

from app.database import Base, engine
from app.routers import health, ingest, search

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)

# Silence noisy third-party loggers
for _noisy in ("httpx", "sentence_transformers", "huggingface_hub"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create SQLAlchemy tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Load embedding model once
    app.state.embedding_model = SentenceTransformer(settings.embedding_model)

    # Initialise ChromaDB persistent client
    Path(settings.chroma_persist_path).mkdir(parents=True, exist_ok=True)
    app.state.chroma_client = chromadb.PersistentClient(path=settings.chroma_persist_path)

    yield

    # Shutdown
    await engine.dispose()


app = FastAPI(lifespan=lifespan)


app.include_router(health.router)
app.include_router(ingest.router)
app.include_router(search.router)
