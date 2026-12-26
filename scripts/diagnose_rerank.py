r"""Diagnostic : compare hybride et reranker sur quelques questions.

python scripts\diagnose_rerank.py 2 8 9 10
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


def main():
    wanted = {int(a) for a in sys.argv[1:]} or {2, 8, 9, 10}
    queries = [q for q in load_queries(DEFAULT_QUERIES) if q.num in wanted]
    engine = RagEngine()
    for q in queries:
        print(f"\n=== Q{q.num} {q.question}")
        print(f"    attendu : {q.doc_id}, pages {sorted(q.pages)}")
        for mode in ("hybrid", "rerank"):
            print(f"  -- {mode}")
            for rank, p in enumerate(engine.retrieve(q.question, k=5, mode=mode), start=1):
                ok = "OK " if p["doc_id"] == q.doc_id and p["page"] in q.pages else "   "
                snippet = p["text"][:80].replace("\n", " ")
                print(
                    f"  {ok}[{rank}] {p['score']:.4g} | {p['doc_id']} p.{p['page']} | {snippet}..."
                )


if __name__ == "__main__":
    main()
