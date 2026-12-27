"""Service de recherche (torch, embeddings, reranker), séparé de l'API.

uvicorn backend.retriever.main:app --port 8100
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, cast

from fastapi import FastAPI, Request
from pydantic import BaseModel, Field

from app.services.rag_engine import RagEngine
from backend.api.schemas import RagMode


class RetrieveRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    k: int = Field(default=5, ge=1, le=10)
    mode: RagMode = "rerank"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.engine = await asyncio.to_thread(RagEngine)
    app.state.lock = asyncio.Semaphore(1)
    yield


app = FastAPI(title="SurvivalOps Retriever", lifespan=lifespan)


@app.post("/retrieve")
async def retrieve(query: RetrieveRequest, request: Request) -> list[dict[str, Any]]:
    state = request.app.state
    async with state.lock:
        passages = await asyncio.to_thread(
            state.engine.retrieve, query.question, query.k, query.mode
        )
    return cast(list[dict[str, Any]], passages)


@app.get("/health")
async def health(request: Request) -> dict[str, str]:
    await asyncio.to_thread(request.app.state.engine.ping)
    return {"status": "ok"}
