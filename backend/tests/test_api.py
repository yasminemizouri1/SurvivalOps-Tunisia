"""Tests de l'API sans Qdrant, PostgreSQL ni LLM (moteur et base factices).

python -m unittest backend.tests.test_api -v
"""

import json
import unittest

import httpx

from backend.api import llm
from backend.api.config import settings
from backend.api.main import app, get_store


class FakeEngine:
    def retrieve(self, question, k=5, mode="hybrid"):
        return [
            {"doc_id": "doc", "page": 1, "category": "cdc", "score": 0.5, "text": "Boil water."}
        ]


class FakeStore:
    def __init__(self):
        self.saved = []

    async def add_message(self, session_id, role, content, **extra):
        self.saved.append((role, content, extra))


class TestApi(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        import asyncio

        settings.llm_mode = "mock"
        llm.MOCK_DELAY_S = 0
        settings.rag_mode = "hybrid"
        self.store = FakeStore()
        app.state.engine = FakeEngine()
        app.state.lock = asyncio.Semaphore(1)
        app.dependency_overrides[get_store] = lambda: self.store
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        )

    async def asyncTearDown(self):
        await self.client.aclose()
        app.dependency_overrides.clear()

    async def test_flux_status_tokens_done(self):
        response = await self.client.post(
            "/api/v1/chat/stream", json={"prompt": "Comment traiter l'eau ?"}
        )
        events = [
            json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
        ]
        types = [e["type"] for e in events]
        self.assertEqual(types[0], "status")
        self.assertLess(types.index("sources"), types.index("token"))
        citations = events[types.index("sources")]["citations"]
        self.assertEqual(citations[0]["text"], "Boil water.")
        self.assertEqual(citations[0]["score_type"], "rrf")
        self.assertIn("total_latency_ms", events[-1])
        self.assertEqual(types[-1], "done")
        self.assertEqual(events[-1]["sources"][0]["doc_id"], "doc")
        self.assertEqual([role for role, _, _ in self.store.saved], ["user", "assistant"])

    async def test_prompt_trop_court_refuse(self):
        response = await self.client.post("/api/v1/chat/stream", json={"prompt": "a"})
        self.assertEqual(response.status_code, 422)

    async def test_openapi_decrit_le_flux(self):
        schema = (await self.client.get("/openapi.json")).json()
        self.assertIn("StreamChunkDTO", schema["components"]["schemas"])


if __name__ == "__main__":
    unittest.main()
