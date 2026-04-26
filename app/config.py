from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    groq_api_key: str
    hf_token: str | None = None

    langsmith_api_key: str | None = None
    langsmith_tracing: str = "true"          
    langsmith_project: str = "expert-search-copilot"
    langsmith_endpoint: str = "https://api.smith.langchain.com"

    groq_model: str = "llama-3.3-70b-versatile"
    embedding_model: str = "BAAI/bge-m3"

    top_k: int = 5
    data_path: str = "data/experts.csv"
    chroma_persist_path: str = "./data/chroma"
    sqlite_db_path: str = "./data/conversations.db"

    conversation_window: int = 4
    summarize_threshold: int = 5


settings = Settings()
