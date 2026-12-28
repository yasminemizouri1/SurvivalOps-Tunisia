"""DTOs Pydantic v2 de l'API."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

RagMode = Literal["dense", "hybrid", "rerank"]


class QueryRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    prompt: str = Field(
        min_length=3,
        max_length=1000,
        description="Question de l'utilisateur",
        examples=["Comment rendre l'eau potable en urgence ?"],
    )
    session_id: UUID | None = Field(default=None, description="Conversation à poursuivre")
    top_k: int = Field(default=5, ge=1, le=10, description="Nombre de passages")
    mode: RagMode | None = Field(default=None, description="Mode de recherche (défaut du serveur)")


class CitationDTO(BaseModel):
    doc_id: str
    page: int = Field(ge=1)
    category: str
    score: float
    snippet: str = Field(max_length=300)
    text: str = Field(description="Texte intégral du chunk")
    score_type: Literal["cross_encoder", "rrf", "cosine"] = Field(description="Nature du score")


class StreamChunkDTO(BaseModel):
    """Un événement SSE : status, sources, token, done ou error."""

    type: Literal["status", "sources", "token", "done", "error"]
    message: str | None = None
    content: str | None = None
    citations: list[CitationDTO] | None = Field(default=None, description="Événement sources")
    sources: list[CitationDTO] | None = Field(default=None, description="Rappel dans done")
    total_latency_ms: int | None = Field(default=None, ge=0, description="Durée totale (done)")
    session_id: UUID | None = None
    retrieval_ms: int | None = Field(default=None, ge=0, description="Durée de la recherche")
    ttft_ms: int | None = Field(default=None, ge=0, description="Délai avant le premier token")
    latency_ms: int | None = Field(default=None, ge=0, description="Durée totale")


class StoredCitationDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    doc_id: str
    page: int
    score: float


class MessageDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: Literal["user", "assistant"]
    content: str
    status: str
    latency_ms: int | None
    created_at: datetime
    citations: list[StoredCitationDTO]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    qdrant: bool
    postgres: bool
    rag_engine: bool
    llm_mode: str
