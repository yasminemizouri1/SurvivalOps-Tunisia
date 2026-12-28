"""Configuration lue dans .env (jamais de secret dans le code)."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _database_url() -> URL:
    return URL.create(
        "postgresql+asyncpg",
        username=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DB"),
    )


@dataclass
class Settings:
    # "mock" : tokens factices, aucun quota consommé ; "gemini" : vrai LLM
    llm_mode: str = os.getenv("LLM_MODE", "mock")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "")
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    # "hybrid" par défaut : le reranker ajoute plusieurs secondes sur CPU
    rag_mode: str = os.getenv("RAG_MODE", "hybrid")
    # distinct de EMBED_MODEL, qui désigne les embeddings de Ragas dans .env
    embed_model: str = os.getenv("RAG_EMBED_MODEL", "BAAI/bge-m3")
    # vide : le moteur tourne dans le processus de l'API (développement)
    retriever_url: str = os.getenv("RETRIEVER_URL", "")
    neo4j_uri: str = os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687")
    neo4j_user: str = os.getenv("NEO4J_USER", "neo4j")
    neo4j_password: str = os.getenv("NEO4J_PASSWORD", "")
    database_url: URL = field(default_factory=_database_url)


settings = Settings()
