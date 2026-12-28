"""Tests unitaires : DTOs, fusion RRF, moteur de recherche, prompt, LLM et accès SQL."""

import sys
import types
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest
from pydantic import ValidationError

from app.services import rag_engine
from app.services.rag_engine import RRF_K, RagEngine, rrf_fuse
from backend.api import llm
from backend.api.config import settings
from backend.api.database import Store
from backend.api.retrieval import RemoteEngine
from backend.api.schemas import QueryRequest

# --- validation des entrées -------------------------------------------------


@pytest.mark.parametrize(
    "payload",
    [
        {"prompt": ""},
        {"prompt": "   "},
        {"prompt": "ab"},
        {"prompt": "x" * 1001},
        {"prompt": "eau", "top_k": 0},
        {"prompt": "eau", "top_k": 11},
        {"prompt": "eau", "mode": "autre"},
        {"prompt": "eau", "champ_inconnu": 1},
    ],
)
def test_requete_invalide_refusee(payload: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        QueryRequest.model_validate(payload)


def test_requete_valide_et_valeurs_par_defaut() -> None:
    query = QueryRequest(prompt="  eau  ")
    assert (query.prompt, query.top_k, query.mode) == ("eau", 5, None)


# --- fusion RRF -------------------------------------------------------------


def test_rrf_additionne_les_rangs() -> None:
    scores = dict(rrf_fuse([["a", "b"], ["b", "c"]]))
    assert scores["b"] == pytest.approx(1 / (RRF_K + 2) + 1 / (RRF_K + 1))
    assert scores["b"] > scores["a"] > scores["c"]


# --- moteur de recherche, modèles mockés ------------------------------------


def engine_with(translate: Any = None) -> RagEngine:
    return RagEngine(translate=translate, embed_model="intfloat/multilingual-e5-base")


@pytest.mark.usefixtures("fake_models")
def test_moteur_lit_tout_le_corpus() -> None:
    assert len(engine_with().ids) == 5


def test_mode_dense(fake_models: types.SimpleNamespace) -> None:
    engine = engine_with()
    assert [p["id"] for p in engine.retrieve("water", k=2, mode="dense")] == ["2", "1"]
    assert fake_models.embedder.encode.call_args.args[0] == "query: water"
    assert "total_ms" in engine.last_timings


@pytest.mark.usefixtures("fake_models")
def test_mode_hybride_traduit_la_question_pour_bm25() -> None:
    translate = MagicMock(return_value="boil water")
    passages = engine_with(translate).retrieve("faire bouillir l'eau", k=3, mode="hybrid")
    translate.assert_called_once_with("faire bouillir l'eau")
    assert passages[0]["id"] == "1"


def test_mode_rerank_trie_par_score_cross_encoder(fake_models: types.SimpleNamespace) -> None:
    passages = engine_with().retrieve("water", k=2)
    assert passages[0]["doc_id"] == "doc1"
    assert passages[0]["score"] == pytest.approx(0.9)
    fake_models.reranker.predict.assert_called_once()


@pytest.mark.usefixtures("fake_models")
def test_mode_inconnu() -> None:
    with pytest.raises(ValueError):
        engine_with().retrieve("water", mode="autre")


def test_collection_absente(fake_models: types.SimpleNamespace) -> None:
    fake_models.qdrant.collection_exists.return_value = False
    with pytest.raises(RuntimeError):
        engine_with()


def test_raccourci_retrieve_reutilise_le_moteur(monkeypatch: pytest.MonkeyPatch) -> None:
    factory = MagicMock()
    monkeypatch.setattr(rag_engine, "RagEngine", factory)
    monkeypatch.setattr(rag_engine, "_engine", None)
    rag_engine.retrieve("eau")
    rag_engine.retrieve("eau")
    factory.assert_called_once()


def test_traducteur_local(monkeypatch: pytest.MonkeyPatch) -> None:
    transformers = types.ModuleType("transformers")
    utils = types.ModuleType("transformers.utils")
    tokenizer = MagicMock()
    tokenizer.decode.return_value = "water"
    transformers.MarianTokenizer = MagicMock()  # type: ignore[attr-defined]
    transformers.MarianTokenizer.from_pretrained.return_value = tokenizer
    transformers.MarianMTModel = MagicMock()  # type: ignore[attr-defined]
    utils.logging = MagicMock()  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "transformers", transformers)
    monkeypatch.setitem(sys.modules, "transformers.utils", utils)
    assert rag_engine.make_local_translator()("eau") == "water"


# --- LLM ----------------------------------------------------------------------


def test_prompt_numerote_les_passages() -> None:
    passage = {"doc_id": "d", "page": 2, "text": "Texte."}
    prompt = llm.build_prompt("Question ?", [passage, passage])
    assert "[1] (d, p. 2) Texte." in prompt
    assert "[2] (d, p. 2) Texte." in prompt


async def test_llm_reel_mocke(monkeypatch: pytest.MonkeyPatch) -> None:
    def chunk(text: str | None) -> types.SimpleNamespace:
        delta = types.SimpleNamespace(content=text)
        return types.SimpleNamespace(choices=[types.SimpleNamespace(delta=delta)])

    stream = MagicMock()
    stream.__aenter__ = AsyncMock()
    stream.__aexit__ = AsyncMock(return_value=False)
    stream.__aiter__.return_value = [chunk("Bon"), chunk(None), chunk("jour")]
    openai = MagicMock()
    openai.chat.completions.create = AsyncMock(return_value=stream)
    openai.__aenter__ = AsyncMock(return_value=openai)
    openai.__aexit__ = AsyncMock(return_value=False)
    monkeypatch.setattr(llm, "AsyncOpenAI", MagicMock(return_value=openai))
    monkeypatch.setattr(settings, "llm_mode", "gemini")

    assert [token async for token in llm.stream_answer("q", [])] == ["Bon", "jour"]


# --- accès SQL, session mockée ----------------------------------------------


def store_with(db: AsyncMock) -> Store:
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=db)
    context.__aexit__ = AsyncMock(return_value=False)
    store = Store(MagicMock())
    store.sessions = MagicMock(return_value=context)
    store.sessions.begin.return_value = context
    return store


@pytest.mark.parametrize(("existing", "added"), [(None, 2), (object(), 1)])
async def test_add_message_cree_la_conversation_si_besoin(existing: object, added: int) -> None:
    db = AsyncMock()
    db.add = MagicMock()
    db.get.return_value = existing
    citation = {"doc_id": "d", "page": 1, "score": 0.5}
    await store_with(db).add_message(uuid4(), "assistant", "ok", citations=[citation])
    assert db.add.call_count == added
    assert db.add.call_args.args[0].citations[0].doc_id == "d"


async def test_ping_et_lecture_des_messages() -> None:
    db = AsyncMock()
    db.scalars.return_value = ["m1"]
    store = store_with(db)
    assert await store.ping() is True
    assert await store.messages(uuid4()) == ["m1"]


async def test_creation_des_tables() -> None:
    connection = AsyncMock()
    engine = MagicMock()
    engine.begin.return_value.__aenter__ = AsyncMock(return_value=connection)
    engine.begin.return_value.__aexit__ = AsyncMock(return_value=False)
    await Store(engine).create_tables()
    connection.run_sync.assert_awaited_once()


# --- client du service de recherche ------------------------------------------


def remote_with(status: int) -> RemoteEngine:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json=[{"doc_id": "d"}])

    transport = httpx.MockTransport(handler)
    return RemoteEngine("http://retriever", httpx.Client(transport=transport, base_url="http://r"))


def test_moteur_distant() -> None:
    engine = remote_with(200)
    assert engine.retrieve("eau", 1, "hybrid") == [{"doc_id": "d"}]
    engine.ping()


def test_moteur_distant_en_panne(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(httpx.HTTPStatusError):
        remote_with(503).retrieve("eau")

    factory = MagicMock()
    monkeypatch.setattr(httpx, "Client", factory)
    RemoteEngine("http://retriever")
    assert factory.call_args.kwargs["base_url"] == "http://retriever"


def test_ping_du_moteur_local(fake_models: types.SimpleNamespace) -> None:
    engine_with().ping()
    fake_models.qdrant.count.assert_called_once()
