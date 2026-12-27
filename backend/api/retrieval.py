"""Client du service de recherche : l'API reste légère, les modèles vivent ailleurs."""

from typing import Any, cast

import httpx


class RemoteEngine:
    """Même interface que RagEngine (retrieve, ping), mais par HTTP.

    Les méthodes sont bloquantes : l'API les appelle dans un thread.
    """

    def __init__(self, url: str, client: httpx.Client | None = None) -> None:
        # le reranker est lent sur CPU : délai large pour la lecture
        self.client = client or httpx.Client(base_url=url, timeout=httpx.Timeout(120, connect=5))

    def retrieve(self, question: str, k: int = 5, mode: str = "rerank") -> list[dict[str, Any]]:
        response = self.client.post("/retrieve", json={"question": question, "k": k, "mode": mode})
        response.raise_for_status()
        return cast(list[dict[str, Any]], response.json())

    def ping(self) -> None:
        self.client.get("/health", timeout=5).raise_for_status()
