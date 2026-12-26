"""Benchmark Recall@5 : vecteurs seuls, hybride, hybride + reranker.

python scripts\benchmark_hybrid.py
"""

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from benchmark import DEFAULT_QUERIES, load_queries

from app.services.rag_engine import RagEngine

MODES = ("dense", "hybrid", "rerank")
LABELS = {
    "dense": "Vecteurs seuls",
    "hybrid": "Hybride (vecteurs + BM25 + RRF)",
    "rerank": "Hybride + reranker",
}


def ranks(points, q):
    rank_exact = rank_doc = None
    for rank, p in enumerate(points, start=1):
        same_doc = p["doc_id"] == q.doc_id
        if same_doc and rank_doc is None:
            rank_doc = rank
        if same_doc and p["page"] in q.pages and rank_exact is None:
            rank_exact = rank
    return rank_exact, rank_doc


def fmt(r):
    exact, doc = r
    return str(exact) if exact else (f"doc {doc}" if doc else "-")


def main():
    queries = load_queries(DEFAULT_QUERIES)
    print(f"{len(queries)} requêtes. Chargement du moteur...")
    engine = RagEngine()
    engine.retrieve(queries[0].question, mode="rerank")  # chauffage

    results = {m: [] for m in MODES}
    times = {m: [] for m in MODES}
    for q in queries:
        for mode in MODES:
            points = engine.retrieve(q.question, k=5, mode=mode)
            results[mode].append(ranks(points, q))
            times[mode].append(engine.last_timings["total_ms"])
        print(
            f"Q{q.num:<2} "
            + " | ".join(f"{m}: {fmt(results[m][-1]):<6}" for m in MODES)
            + f"  {q.question[:50]}"
        )

    n = len(queries)
    lines = [
        "# Benchmark Recall@5 : séance 3 (hybride + reranker)",
        "",
        f"{n} requêtes (docs/benchmark_queries.md), collection guides_bge, modèle BAAI/bge-m3, "
        "reranker BAAI/bge-reranker-base (10 candidats), traduction fr→en par opus-mt pour BM25.",
        "",
        "| Mode | Recall@5 (doc + page) | Recall@5 (doc seul) | Temps moyen par requête |",
        "|---|---|---|---|",
    ]
    for m in MODES:
        exact = sum(1 for e, _ in results[m] if e)
        doc = sum(1 for _, d in results[m] if d)
        lines.append(
            f"| {LABELS[m]} | {exact / n:.2f} ({exact}/{n}) | {doc / n:.2f} ({doc}/{n}) | "
            f"{sum(times[m]) / n:.0f} ms |"
        )
    lines += [
        "",
        "## Détail (rang du premier bon résultat, « doc N » = bon document mais mauvaise page, « - » = absent)",
        "",
        "| # | Question | " + " | ".join(LABELS[m] for m in MODES) + " |",
        "|---|---|" + "---|" * len(MODES),
    ]
    for i, q in enumerate(queries):
        lines.append(
            f"| {q.num} | {q.question} | " + " | ".join(fmt(results[m][i]) for m in MODES) + " |"
        )
    report = "\n".join(lines) + "\n"
    print("\n" + report)
    (ROOT / "docs" / "benchmark_s3.md").write_text(report, encoding="utf-8")
    print("Résultats écrits dans docs/benchmark_s3.md")


if __name__ == "__main__":
    main()
