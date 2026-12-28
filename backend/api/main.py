"""API FastAPI : recherche hybride + réponse en streaming SSE.

uvicorn backend.api.main:app --port 8000
"""

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Literal, cast
from uuid import UUID, uuid4

import anyio
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import create_async_engine
from sse_starlette.sse import EventSourceResponse

from app.services.rag_engine import RagEngine
from backend.agents.graph import SafeRouteGraph
from backend.agents.inventory import Inventory
from backend.agents.itinerary import ShelterRoute, routes_to_shelters
from backend.agents.router import Decision, route
from backend.agents.scenario import load_scenario
from backend.agents.tools import graph_answer, sql_answer
from backend.api.config import settings
from backend.api.database import Message, Store
from backend.api.llm import stream_answer
from backend.api.retrieval import RemoteEngine
from backend.api.schemas import (
    CitationDTO,
    HealthResponse,
    MapDTO,
    MessageDTO,
    PositionDTO,
    QueryRequest,
    ResourceEntryDTO,
    ResourceInput,
    ShelterRouteDTO,
    StreamChunkDTO,
    SurvivorsDTO,
)

log = logging.getLogger("survivalops")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Charge les modèles et ouvre le pool PostgreSQL une seule fois."""
    db_engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    try:
        app.state.store = Store(db_engine)
        await app.state.store.create_tables()
        app.state.inventory = Inventory(db_engine)
        await app.state.inventory.setup()
        app.state.graph = SafeRouteGraph.connect(
            settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password
        )
        try:
            await app.state.graph.setup()
        except Exception:  # les documents et les calculs restent disponibles
            log.exception("Neo4j injoignable : les itinéraires sont indisponibles")
        app.state.engine = (
            RemoteEngine(settings.retriever_url)
            if settings.retriever_url
            else await asyncio.to_thread(RagEngine, embed_model=settings.embed_model)
        )
        # une seule recherche à la fois : les modèles saturent déjà le CPU (backpressure)
        app.state.lock = asyncio.Semaphore(1)
        yield
    finally:
        if graph := getattr(app.state, "graph", None):
            await graph.close()
        await db_engine.dispose()


app = FastAPI(title="SurvivalOps Tunisia API", version="0.1.0", lifespan=lifespan)


def get_store(request: Request) -> Store:
    return cast(Store, request.app.state.store)


async def search(app: FastAPI, question: str, k: int, mode: str) -> list[dict[str, Any]]:
    """retrieve() est bloquant : il tourne dans un thread. shield garde le verrou
    jusqu'à la fin du calcul, même si le client se déconnecte."""

    async def locked() -> list[dict[str, Any]]:
        async with app.state.lock:
            passages = await asyncio.to_thread(app.state.engine.retrieve, question, k, mode)
            return cast(list[dict[str, Any]], passages)

    return await asyncio.shield(locked())


def event(**fields: Any) -> dict[str, str]:
    return {"data": StreamChunkDTO(**fields).model_dump_json(exclude_none=True)}


async def tool_events(
    app: FastAPI, decision: Decision, session_id: UUID, store: Store
) -> AsyncIterator[dict[str, str]]:
    """Calcul SQL ou graphe : réponse construite à partir des données, sans LLM."""
    started = time.perf_counter()
    path: list[str] = []
    if decision.tool == "sql":
        yield event(type="status", message="Calcul sur les stocks...")
        answer = await sql_answer(decision, app.state.inventory)
    else:
        yield event(type="status", message="Recherche d'un itinéraire...")
        answer, found = await graph_answer(decision, app.state.graph)
        path = found.path if found else []
    latency = round((time.perf_counter() - started) * 1000)
    yield event(type="tool", tool=decision.tool, path=path)
    yield event(type="token", content=answer)
    await store.add_message(session_id, "assistant", answer, latency_ms=latency)
    yield event(
        type="done",
        session_id=session_id,
        ttft_ms=latency,
        latency_ms=latency,
        total_latency_ms=latency,
    )


async def chat_events(
    app: FastAPI, query: QueryRequest, store: Store
) -> AsyncIterator[dict[str, str]]:
    started = time.perf_counter()

    def elapsed() -> int:
        return round((time.perf_counter() - started) * 1000)

    session_id = query.session_id or uuid4()
    answer: list[str] = []
    citations: list[dict[str, Any]] = []
    ttft_ms = retrieval_ms = None
    saved = False
    try:
        yield event(type="status", message="Recherche...", session_id=session_id)
        await store.add_message(session_id, "user", query.prompt)
        decision = route(query.prompt)
        log.info("Routage : %s (%s)", decision.tool, decision.reason)
        if decision.tool != "rag":
            async for item in tool_events(app, decision, session_id, store):
                yield item
            return
        search_started = time.perf_counter()
        mode = query.mode or settings.rag_mode
        passages = await search(app, query.prompt, query.top_k, mode)
        score_types: dict[str, Literal["cross_encoder", "rrf", "cosine"]] = {
            "rerank": "cross_encoder",
            "hybrid": "rrf",
            "dense": "cosine",
        }
        score_type = score_types[mode]
        retrieval_ms = round((time.perf_counter() - search_started) * 1000)
        citations = [
            CitationDTO(
                doc_id=p["doc_id"],
                page=p["page"],
                category=p["category"],
                score=p["score"],
                snippet=p["text"][:300],
                text=p["text"],
                score_type=score_type,
            ).model_dump()
            for p in passages
        ]

        yield event(type="sources", citations=citations)
        yield event(type="status", message="Génération...")
        async for token in stream_answer(query.prompt, passages):
            ttft_ms = ttft_ms if ttft_ms is not None else elapsed()
            answer.append(token)
            yield event(type="token", content=token)

        latency = elapsed()
        await store.add_message(
            session_id, "assistant", "".join(answer), latency_ms=latency, citations=citations
        )
        saved = True
        yield event(
            type="done",
            session_id=session_id,
            sources=citations,
            retrieval_ms=retrieval_ms,
            ttft_ms=ttft_ms,
            latency_ms=latency,
            total_latency_ms=latency,
        )
    except Exception:
        log.exception("Échec du flux de chat")
        yield event(type="error", message="La génération a échoué. Voir les journaux du serveur.")
    finally:
        # client parti ou erreur : on garde la réponse partielle, marquée comme telle
        if not saved and answer:
            with anyio.CancelScope(shield=True):
                await store.add_message(
                    session_id,
                    "assistant",
                    "".join(answer),
                    status="partial",
                    latency_ms=elapsed(),
                    citations=citations,
                )


@app.post(
    "/api/v1/chat/stream",
    response_class=EventSourceResponse,
    responses={
        200: {
            "model": StreamChunkDTO,
            "description": "Flux text/event-stream : un StreamChunkDTO par événement",
        }
    },
)
async def chat_stream(
    query: QueryRequest, request: Request, store: Store = Depends(get_store)
) -> EventSourceResponse:
    return EventSourceResponse(chat_events(request.app, query, store), sep="\n")


@app.get("/api/v1/sessions/{session_id}/messages", response_model=list[MessageDTO])
async def session_messages(session_id: UUID, store: Store = Depends(get_store)) -> list[Message]:
    return await store.messages(session_id)


@app.get("/api/v1/map", response_model=MapDTO)
async def map_data(request: Request) -> MapDTO:
    inventory = request.app.state.inventory
    stocks, survivors = await inventory.stocks(), await inventory.survivors()
    scenario = load_scenario()
    places = [
        {**p, "survivors": survivors.get(p["id"], p["survivors"])} for p in scenario["places"]
    ]
    return MapDTO.model_validate({**scenario, "places": places, "resources": stocks})


@app.put("/api/v1/shelters/{shelter_id}/survivors", status_code=204)
async def set_survivors(shelter_id: str, body: SurvivorsDTO, request: Request) -> None:
    if not await request.app.state.inventory.set_survivors(shelter_id, body.survivors):
        raise HTTPException(404, "Abri introuvable.")


@app.post("/api/v1/routes", response_model=list[ShelterRouteDTO])
async def shelter_routes(position: PositionDTO, request: Request) -> list[ShelterRoute]:
    """POST : la position ne figure ni dans l'URL ni dans les journaux d'accès."""
    try:
        return await routes_to_shelters(request.app.state.graph, position.lat, position.lon)
    except Exception as error:
        log.exception("Calcul des itinéraires impossible")
        raise HTTPException(503, "Les itinéraires sont indisponibles (Neo4j).") from error


@app.get("/api/v1/resources", response_model=list[ResourceEntryDTO])
async def list_resources(request: Request) -> list[dict[str, Any]]:
    return cast(list[dict[str, Any]], await request.app.state.inventory.entries())


@app.post("/api/v1/resources", response_model=ResourceEntryDTO, status_code=201)
async def add_resource(item: ResourceInput, request: Request) -> ResourceEntryDTO:
    new_id = await request.app.state.inventory.add(item.type, item.quantity, item.unit)
    return ResourceEntryDTO(id=new_id, **item.model_dump())


@app.put("/api/v1/resources/{resource_id}", response_model=ResourceEntryDTO)
async def update_resource(
    resource_id: int, item: ResourceInput, request: Request
) -> ResourceEntryDTO:
    inventory = request.app.state.inventory
    if not await inventory.update(resource_id, item.type, item.quantity, item.unit):
        raise HTTPException(404, "Ressource introuvable.")
    return ResourceEntryDTO(id=resource_id, **item.model_dump())


@app.delete("/api/v1/resources/{resource_id}", status_code=204)
async def delete_resource(resource_id: int, request: Request) -> None:
    if not await request.app.state.inventory.remove(resource_id):
        raise HTTPException(404, "Ressource introuvable.")


@app.get("/health", response_model=HealthResponse)
async def health(
    request: Request, response: Response, store: Store = Depends(get_store)
) -> HealthResponse:
    engine = getattr(request.app.state, "engine", None)
    qdrant = postgres = False
    try:
        if engine:
            await asyncio.wait_for(asyncio.to_thread(engine.ping), 5)
            qdrant = True
    except Exception:
        log.exception("Qdrant injoignable")
    try:
        postgres = await asyncio.wait_for(store.ping(), 5)
    except Exception:
        log.exception("PostgreSQL injoignable")
    ok = bool(engine) and qdrant and postgres
    response.status_code = 200 if ok else 503
    return HealthResponse(
        status="ok" if ok else "degraded",
        qdrant=qdrant,
        postgres=postgres,
        rag_engine=bool(engine),
        llm_mode=settings.llm_mode,
    )
