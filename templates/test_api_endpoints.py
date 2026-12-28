"""Tests d'intégration : flux SSE et autres routes, avec HTTPX et le transport ASGI."""

from collections.abc import AsyncIterator
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest
from conftest import sse_events

from backend.api import main
from backend.api.schemas import StreamChunkDTO
from backend.retriever import main as retriever

QUESTION = {"prompt": "Comment traiter l'eau ?"}


async def test_flux_sse(client: httpx.AsyncClient, store: AsyncMock) -> None:
    async with client.stream("POST", "/api/v1/chat/stream", json=QUESTION) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        body = "".join([chunk async for chunk in response.aiter_text()])

    events = sse_events(body)
    for received in events:
        StreamChunkDTO.model_validate(received)  # chaque paquet respecte le contrat
    types = [e["type"] for e in events]
    assert types[:3] == ["status", "sources", "status"]
    assert set(types[3:-1]) == {"token"}
    assert types[-1] == "done"
    assert events[1]["citations"][0]["score_type"] == "rrf"
    assert events[-1]["total_latency_ms"] >= events[-1]["ttft_ms"]
    assert [c.args[1] for c in store.add_message.await_args_list] == ["user", "assistant"]


async def test_erreur_de_recherche(client: httpx.AsyncClient, search_engine: MagicMock) -> None:
    search_engine.retrieve.side_effect = RuntimeError("Qdrant en panne")
    response = await client.post("/api/v1/chat/stream", json=QUESTION)
    last = sse_events(response.text)[-1]
    assert last["type"] == "error"
    assert "Qdrant" not in last["message"]  # pas de détail interne côté client


async def test_reponse_partielle_sauvegardee(
    client: httpx.AsyncClient, store: AsyncMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(question: str, passages: list[dict]) -> AsyncIterator[str]:
        yield "début"
        raise RuntimeError("LLM coupé")

    monkeypatch.setattr(main, "stream_answer", broken)
    response = await client.post("/api/v1/chat/stream", json=QUESTION)
    assert sse_events(response.text)[-1]["type"] == "error"
    assert store.add_message.await_args.args[2] == "début"
    assert store.add_message.await_args.kwargs["status"] == "partial"


async def test_prompt_vide_refuse(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/v1/chat/stream", json={"prompt": ""})
    assert response.status_code == 422


async def test_historique(client: httpx.AsyncClient, store: AsyncMock) -> None:
    store.messages.return_value = [
        {
            "id": 1,
            "role": "user",
            "content": "eau ?",
            "status": "complete",
            "latency_ms": None,
            "created_at": datetime(2026, 1, 1),
            "citations": [],
        }
    ]
    response = await client.get(f"/api/v1/sessions/{uuid4()}/messages")
    assert response.json()[0]["content"] == "eau ?"


async def test_health_ok(client: httpx.AsyncClient) -> None:
    response = await client.get("/health")
    assert (response.status_code, response.json()["status"]) == (200, "ok")


async def test_health_degrade(
    client: httpx.AsyncClient, search_engine: MagicMock, store: AsyncMock
) -> None:
    search_engine.ping.side_effect = ConnectionError
    store.ping.side_effect = ConnectionError
    response = await client.get("/health")
    assert response.status_code == 503
    assert response.json()["qdrant"] is False
    assert response.json()["postgres"] is False


async def test_lifespan_ouvre_et_ferme(monkeypatch: pytest.MonkeyPatch) -> None:
    database = AsyncMock()
    store = AsyncMock()
    monkeypatch.setattr(main, "create_async_engine", MagicMock(return_value=database))
    monkeypatch.setattr(main, "Store", MagicMock(return_value=store))
    monkeypatch.setattr(main, "RagEngine", MagicMock())
    monkeypatch.setattr(main, "Inventory", MagicMock(return_value=AsyncMock()))
    graph = AsyncMock()
    graph.setup.side_effect = ConnectionError  # Neo4j absent : l'API démarre quand même
    monkeypatch.setattr(main.SafeRouteGraph, "connect", MagicMock(return_value=graph))
    async with main.lifespan(main.app):
        assert main.get_store(MagicMock(app=main.app)) is store
    store.create_tables.assert_awaited_once()
    database.dispose.assert_awaited_once()
    del main.app.state.engine


async def test_lifespan_avec_service_de_recherche(monkeypatch: pytest.MonkeyPatch) -> None:
    remote = MagicMock()
    monkeypatch.setattr(main, "RemoteEngine", remote)
    monkeypatch.setattr(main.settings, "retriever_url", "http://retriever:8100")
    monkeypatch.setattr(main, "create_async_engine", MagicMock(return_value=AsyncMock()))
    monkeypatch.setattr(main, "Store", MagicMock(return_value=AsyncMock()))
    monkeypatch.setattr(main, "Inventory", MagicMock(return_value=AsyncMock()))
    graph = AsyncMock()
    graph.setup.side_effect = ConnectionError  # Neo4j absent : l'API démarre quand même
    monkeypatch.setattr(main.SafeRouteGraph, "connect", MagicMock(return_value=graph))
    async with main.lifespan(main.app):
        assert main.app.state.engine is remote.return_value
    remote.assert_called_once_with("http://retriever:8100")
    del main.app.state.engine


async def test_service_de_recherche(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = MagicMock()
    engine.retrieve.return_value = [{"doc_id": "d"}]
    monkeypatch.setattr(retriever, "RagEngine", MagicMock(return_value=engine))
    transport = httpx.ASGITransport(app=retriever.app)
    async with (
        retriever.lifespan(retriever.app),
        httpx.AsyncClient(transport=transport, base_url="http://test") as http,
    ):
        response = await http.post("/retrieve", json={"question": "eau potable", "k": 2})
        assert response.json() == [{"doc_id": "d"}]
        assert (await http.get("/health")).json() == {"status": "ok"}
    engine.retrieve.assert_called_once_with("eau potable", 2, "rerank")
    engine.ping.assert_called_once()
