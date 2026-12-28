"""DTOs Pydantic v2 de l'API."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.agents.scenario import UNITS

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
    """Un événement SSE : status, tool, sources, token, done ou error."""

    type: Literal["status", "tool", "sources", "token", "done", "error"]
    message: str | None = None
    tool: Literal["rag", "sql", "graph"] | None = Field(default=None, description="Outil choisi")
    path: list[str] | None = Field(default=None, description="Lieux de l'itinéraire")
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


class PlaceDTO(BaseModel):
    id: str
    name: str
    kind: Literal["abri", "hopital"]
    governorate: str
    zone: str
    lat: float
    lon: float
    capacity: int
    survivors: int
    risk_level: Literal["faible", "moyen", "eleve"]


class RoadDTO(BaseModel):
    source: str
    target: str
    km: float


class ResourceDTO(BaseModel):
    type: str
    unit: str
    quantity: float


class ResourceInput(BaseModel):
    """Une ligne de stock saisie par l'utilisateur."""

    model_config = ConfigDict(str_strip_whitespace=True, str_to_lower=False, extra="forbid")

    type: str = Field(min_length=2, max_length=40)
    quantity: float = Field(ge=0, le=1_000_000_000)
    unit: str = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def check_unit(self) -> "ResourceInput":
        self.type = self.type.lower()
        expected = UNITS.get(self.type)
        if expected and self.unit != expected:
            raise ValueError(f"L'unité de « {self.type} » doit être « {expected} ».")
        return self


class ResourceEntryDTO(BaseModel):
    id: int
    type: str
    quantity: float
    unit: str


class PositionDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class SurvivorsDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    survivors: int = Field(ge=0, le=10_000, description="Peut dépasser la capacité (surpeuplement)")


class ShelterRouteDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    shelter_id: str
    path: list[str] = Field(description="Vide : aucun itinéraire sûr")
    approach_km: float | None
    total_km: float | None


class MapDTO(BaseModel):
    notice: str
    infected_zones: list[str]
    places: list[PlaceDTO]
    roads: list[RoadDTO]
    resources: list[ResourceDTO]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    qdrant: bool
    postgres: bool
    rag_engine: bool
    llm_mode: str
