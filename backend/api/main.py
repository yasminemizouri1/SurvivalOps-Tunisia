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
from fastapi import Depends, FastAPI, Request, Response
from sqlalchemy.ext.asyncio import create_async_engine
from sse_starlette.sse import EventSourceResponse

from app.services.rag_engine import RagEngine
from backend.api.config import settings
from backend.api.database import Message, Store
from backend.api.llm import stream_answer
from backend.api.retrieval import RemoteEngine
from backend.api.schemas import (
    CitationDTO,
    HealthResponse,
    MessageDTO,
    QueryRequest,
    StreamChunkDTO,
)

log = logging.getLogger("survivalops")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Charge les modèles et ouvre le pool PostgreSQL une seule fois."""
    db_engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    try:
        app.state.store = Store(db_engine)
        await app.state.store.create_tables()
        app.state.engine = (
            RemoteEngine(settings.retriever_url)
            if settings.retriever_url
            else await asyncio.to_thread(RagEngine, embed_model=settings.embed_model)
        )
        # une seule recherche à la fois : les modèles saturent déjà le CPU (backpressure)
        app.state.lock = asyncio.Semaphore(1)
        yield
    finally:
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
