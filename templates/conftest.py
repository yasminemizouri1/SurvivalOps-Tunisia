"""Fixtures partagées : aucune requête réseau, aucun modèle chargé."""

import asyncio
import json
import sys
import types
from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from backend.api import llm
from backend.api.config import settings
from backend.api.main import app, get_store

PASSAGES = [
    {
        "id": "1",
        "doc_id": "guide_eau",
        "page": 3,
        "category": "cdc",
        "score": 0.9,
        "text": "Boil water for one minute.",
    }
]


@pytest.fixture(autouse=True)
def mock_llm_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Jamais de vrai LLM dans les tests, même si .env contient une clé."""
    monkeypatch.setattr(settings, "llm_mode", "mock")
    monkeypatch.setattr(settings, "rag_mode", "hybrid")
    monkeypatch.setattr(settings, "llm_api_key", "cle-factice")
    monkeypatch.setattr(llm, "MOCK_DELAY_S", 0)


@pytest.fixture
def search_engine() -> MagicMock:
    """Recherche vectorielle (retrieve est synchrone, donc MagicMock)."""
    engine = MagicMock()
    engine.retrieve.return_value = PASSAGES
    return engine


@pytest.fixture
def store() -> AsyncMock:
    """Session SQL : toutes les méthodes sont des coroutines."""
    fake = AsyncMock()
    fake.ping.return_value = True
    fake.messages.return_value = []
    return fake


@pytest.fixture
async def client(search_engine: MagicMock, store: AsyncMock) -> AsyncIterator[httpx.AsyncClient]:
    """Client HTTPX branché directement sur l'application (transport ASGI)."""
    app.state.engine = search_engine
    app.state.lock = asyncio.Semaphore(1)
    app.dependency_overrides[get_store] = lambda: store
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        yield http
    app.dependency_overrides.clear()
    del app.state.engine


def sse_events(body: str) -> list[dict[str, Any]]:
    return [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]


@pytest.fixture
def fake_models(monkeypatch: pytest.MonkeyPatch) -> types.SimpleNamespace:
    """Remplace qdrant_client et sentence_transformers pour construire un vrai RagEngine."""
    corpus = {
        1: "boil water to make it safe",
        2: "keep the refrigerator door closed",
        3: "store food away from floods",
        4: "add bleach to disinfect water",
        5: "evacuate before the storm",
    }
    points = [
        types.SimpleNamespace(
            id=i, payload={"text": t, "doc_id": f"doc{i}", "page": i, "category": "cdc"}
        )
        for i, t in corpus.items()
    ]

    qdrant = MagicMock()
    qdrant.collection_exists.return_value = True
    qdrant.scroll.side_effect = [(points[:3], "suite"), (points[3:], None)]
    qdrant.query_points.return_value = types.SimpleNamespace(
        points=[types.SimpleNamespace(id=2, score=0.8), types.SimpleNamespace(id=1, score=0.7)]
    )
    embedder = MagicMock()
    reranker = MagicMock()
    # score élevé pour le passage qui parle de faire bouillir
    reranker.predict.side_effect = lambda pairs: [0.9 if "boil" in t else 0.1 for _, t in pairs]

    qdrant_module = types.ModuleType("qdrant_client")
    qdrant_module.QdrantClient = MagicMock(return_value=qdrant)  # type: ignore[attr-defined]
    st_module = types.ModuleType("sentence_transformers")
    st_module.SentenceTransformer = MagicMock(return_value=embedder)  # type: ignore[attr-defined]
    st_module.CrossEncoder = MagicMock(return_value=reranker)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "qdrant_client", qdrant_module)
    monkeypatch.setitem(sys.modules, "sentence_transformers", st_module)
    return types.SimpleNamespace(qdrant=qdrant, embedder=embedder, reranker=reranker)
