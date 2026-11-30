"""Compare le Top-5 : vecteurs seuls, hybride, hybride + reranker.

    python scripts\demo_hybrid.py
    python scripts\demo_hybrid.py "Comment gérer une épidémie de choléra ?"
"""
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.rag_engine import RagEngine

QUESTION = "Comment rendre l'eau potable en situation d'urgence ?"


def show(title, results, timings):
    print(f"\n--- {title} ---")
    print("  temps (ms) :", {k: round(v) for k, v in timings.items()})
    for rank, p in enumerate(results, start=1):
        snippet = p["text"][:110].replace("\n", " ")
        print(f"[{rank}] {p['score']:.4g} | {p['doc_id']} p.{p['page']} | {snippet}...")


def main():
    question = " ".join(sys.argv[1:]) or QUESTION
    print("Chargement des modèles et de l'index BM25...")
    engine = RagEngine()
    engine.retrieve(question, mode="rerank")  # chauffage
    print("\nQuestion :", question)
    for mode, title in (("dense", "1. Vecteurs seuls (avant)"),
                        ("hybrid", "2. Hybride : vecteurs + BM25 + RRF"),
                        ("rerank", "3. Hybride + reranker (après)")):
        results = engine.retrieve(question, k=5, mode=mode)
        show(title, results, engine.last_timings)


if __name__ == "__main__":
    main()
