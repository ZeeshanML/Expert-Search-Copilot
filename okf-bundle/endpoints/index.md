# Endpoints

The three HTTP routes exposed by the FastAPI app (`app/main.py`), each thin —
real logic lives in `processes/` and `components/`.

- [`health.md`](/endpoints/health.md) (API Endpoint) — `GET /health`, reports
  readiness of the embedding model and vector store without touching either.
- [`ingest.md`](/endpoints/ingest.md) (API Endpoint) — `POST /ingest`,
  triggers a full rebuild of the vector index from the experts dataset.
- [`search.md`](/endpoints/search.md) (API Endpoint) — `POST /search`, the
  main entry point: natural-language query in, ranked expert matches out,
  with optional multi-turn conversation context.
