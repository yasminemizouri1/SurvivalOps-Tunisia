"""Moteur de recherche hybride : vecteurs (Qdrant) + BM25 + fusion RRF + reranker cross-encoder.

    from app.services.rag_engine import RagEngine
    engine = RagEngine()
    passages = engine.retrieve("Comment rendre l'eau potable ?", k=5)
    engine.last_timings   # durée en ms de chaque étape

Modes : "dense" (vecteurs seuls), "hybrid" (vecteurs + BM25 + RRF), "rerank" (hybride + reranker).
Variables d'environnement : QDRANT_URL, QDRANT_COLLECTION, EMBED_MODEL, RERANK_MODEL.
"""

from __future__ import annotations

import os
import re
import time
from collections.abc import Callable
from typing import Any

RRF_K = 60  # constante de lissage de la formule RRF

# mots vides anglais, ignores par BM25 (ils sont presents dans presque tous les morceaux)
STOPWORDS = set(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "should",
        "the",
        "to",
        "was",
        "we",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "you",
        "your",
    ]
)

DEFAULT_QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
DEFAULT_COLLECTION = os.getenv("QDRANT_COLLECTION", "guides_bge")
DEFAULT_EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-m3")
DEFAULT_RERANK_MODEL = os.getenv("RERANK_MODEL", "BAAI/bge-reranker-base")
DEFAULT_TRANSLATE_MODEL = "Helsinki-NLP/opus-mt-fr-en"


def tokenize(text: str) -> list[str]:
    """Découpage simple pour BM25 : minuscules, mots alphanumériques."""
    return [w for w in re.findall(r"\w+", text.lower()) if w not in STOPWORDS]


def rrf_fuse(rankings: list[list[str]], k: int = RRF_K) -> list[tuple[str, float]]:
    """Fusion RRF. Chaque liste contient des identifiants triés du meilleur au moins bon.

    score(d) = somme, sur les listes, de 1 / (k + rang(d)), le rang commençant à 1.
    """
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda item: item[1], reverse=True)


def make_local_translator(name: str = DEFAULT_TRANSLATE_MODEL) -> Callable[[str], str]:
    """Traducteur français -> anglais local (aucune clé API, aucun quota)."""
    from transformers import MarianMTModel, MarianTokenizer
    from transformers.utils import logging as hf_logging

    hf_logging.set_verbosity_error()
    tokenizer = MarianTokenizer.from_pretrained(name)
    model = MarianMTModel.from_pretrained(name)

    def translate(text: str) -> str:
        batch = tokenizer([text], return_tensors="pt")
        out = model.generate(**batch, max_new_tokens=64)
        return str(tokenizer.decode(out[0], skip_special_tokens=True))

    translate("test")  # chauffage
    return translate


class RagEngine:
    def __init__(
        self,
        qdrant_url: str = DEFAULT_QDRANT_URL,
        collection: str = DEFAULT_COLLECTION,
        embed_model: str = DEFAULT_EMBED_MODEL,
        rerank_model: str = DEFAULT_RERANK_MODEL,
        translate: Callable[[str], str] | str | None = "local",
    ) -> None:
        """translate : "local" (modèle opus-mt), None (pas de traduction) ou une fonction
        question -> question en anglais. La traduction sert à BM25 : le corpus est en anglais
        et BM25 ne traverse pas les langues."""
        from qdrant_client import QdrantClient
        from rank_bm25 import BM25Okapi
        from sentence_transformers import CrossEncoder, SentenceTransformer

        self.collection = collection
        self.client = QdrantClient(url=qdrant_url, check_compatibility=False, timeout=60)
        if not self.client.collection_exists(collection):
            raise RuntimeError(f"La collection '{collection}' n'existe pas dans Qdrant.")

        self.embedder = SentenceTransformer(embed_model)
        self.query_prefix = "query: " if "e5" in embed_model.lower() else ""
        self.reranker = CrossEncoder(rerank_model)
        self.translate: Callable[[str], str] | None = (
            make_local_translator() if translate == "local" else translate  # type: ignore[assignment]
        )

        # Tous les chunks sont lus une fois depuis Qdrant pour construire l'index BM25.
        self.payloads: dict[str, dict[str, Any]] = {}
        offset = None
        while True:
            points, offset = self.client.scroll(
                collection, limit=512, offset=offset, with_payload=True, with_vectors=False
            )
            for p in points:
                self.payloads[str(p.id)] = p.payload
            if offset is None:
                break
        self.ids = list(self.payloads)
        self.bm25 = BM25Okapi([tokenize(self.payloads[i]["text"]) for i in self.ids])
        self.last_timings: dict[str, float] = {}

    def ping(self) -> None:
        """Lève une exception si Qdrant ne répond plus."""
        self.client.count(self.collection)

    # --- étapes ---------------------------------------------------------------
    def _dense(self, question: str, n: int) -> list[tuple[str, float]]:
        vector = self.embedder.encode(
            self.query_prefix + question, normalize_embeddings=True
        ).tolist()
        result = self.client.query_points(
            self.collection, query=vector, limit=n, with_payload=False
        )
        return [(str(p.id), p.score) for p in result.points]

    def _sparse(self, text: str, n: int) -> list[str]:
        scores = self.bm25.get_scores(tokenize(text))
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:n]
        return [self.ids[i] for i in order if scores[i] > 0]

    def _format(self, point_id: str, score: float) -> dict[str, Any]:
        p = self.payloads[point_id]
        return {
            "id": point_id,
            "text": p["text"],
            "doc_id": p["doc_id"],
            "page": p["page"],
            "category": p["category"],
            "score": float(score),
        }

    # --- API publique ---------------------------------------------------------
    def retrieve(
        self,
        question: str,
        k: int = 5,
        mode: str = "rerank",
        n_candidates: int = 20,
        rerank_candidates: int = 10,
    ) -> list[dict[str, Any]]:
        """Renvoie les k meilleurs passages (dicts : text, doc_id, page, category, score).

        n_candidates : taille des listes dense et BM25 avant fusion.
        rerank_candidates : nombre de candidats fusionnés envoyés au reranker (lent sur CPU).
        """
        if mode not in ("dense", "hybrid", "rerank"):
            raise ValueError("mode doit être 'dense', 'hybrid' ou 'rerank'")
        t: dict[str, float] = {}

        t0 = time.perf_counter()
        dense = self._dense(question, n_candidates)
        t["dense_ms"] = (time.perf_counter() - t0) * 1000
        if mode == "dense":
            t["total_ms"] = t["dense_ms"]
            self.last_timings = t
            return [self._format(i, s) for i, s in dense[:k]]

        t0 = time.perf_counter()
        english = self.translate(question) if self.translate else question
        t["translate_ms"] = (time.perf_counter() - t0) * 1000

        t0 = time.perf_counter()
        sparse = self._sparse(english, n_candidates)
        t["bm25_ms"] = (time.perf_counter() - t0) * 1000

        t0 = time.perf_counter()
        fused = rrf_fuse([[i for i, _ in dense], sparse])
        t["rrf_ms"] = (time.perf_counter() - t0) * 1000

        if mode == "hybrid":
            t["total_ms"] = sum(t.values())
            self.last_timings = t
            return [self._format(i, s) for i, s in fused[:k]]

        t0 = time.perf_counter()
        candidates = [i for i, _ in fused[:rerank_candidates]]
        scores = self.reranker.predict([(english, self.payloads[i]["text"]) for i in candidates])
        ranked = sorted(zip(candidates, scores, strict=True), key=lambda x: x[1], reverse=True)[:k]
        t["rerank_ms"] = (time.perf_counter() - t0) * 1000
        t["total_ms"] = sum(t.values())
        self.last_timings = t
        return [self._format(i, s) for i, s in ranked]


_engine: RagEngine | None = None


def retrieve(question: str, k: int = 5, mode: str = "rerank") -> list[dict[str, Any]]:
    """Raccourci : crée le moteur au premier appel, puis le réutilise."""
    global _engine
    if _engine is None:
        _engine = RagEngine()
    return _engine.retrieve(question, k=k, mode=mode)
