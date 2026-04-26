from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    conversation_id: str | None = None


class ExpertResult(BaseModel):
    id: str
    name: str
    title: str
    company: str
    location: str
    industry: str
    years_experience: int
    skills: list[str]
    match_reason: str


class SearchResponse(BaseModel):
    results: list[ExpertResult]
    conversation_id: str | None = None
    rewritten_query: str | None = None


class IngestResponse(BaseModel):
    status: str
    experts_indexed: int


class HealthResponse(BaseModel):
    status: str
    vector_store: str       
    embedding_model: str    
