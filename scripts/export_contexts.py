"""Exporte les passages trouvés par retrieve() pour chaque question du golden dataset.

    python scripts\export_contexts.py

Sortie : data/retrieval_contexts.json (a donner a Ayoub pour Ragas, sans Qdrant ni LLM).
"""
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.services.rag_engine import RagEngine

MODES = ("dense", "hybrid", "rerank")
GOLDEN = ROOT / "data" / "benchmark_golden.json"
OUT = ROOT / "data" / "retrieval_contexts.json"


def expected_pages(value):
    values = value if isinstance(value, list) else [value]
    return {str(v) for v in values}


def main():
    items = json.loads(GOLDEN.read_text(encoding="utf-8"))
    engine = RagEngine(embed_model="BAAI/bge-m3")
    out = []
    for it in items:
        pages = expected_pages(it["page"])
        row = {"id": it["id"], "question": it["question"], "doc_id": it["doc_id"],
               "page": it["page"], "modes": {}}
        flags = []
        for mode in MODES:
            points = engine.retrieve(it["question"], k=5, mode=mode)
            found = any(p["doc_id"] == it["doc_id"] and str(p["page"]) in pages for p in points)
            row["modes"][mode] = {
                "found": found,
                "latency_ms": round(engine.last_timings["total_ms"]),
                "sources": [{"doc_id": p["doc_id"], "page": p["page"]} for p in points],
                "contexts": [p["text"] for p in points],
            }
            flags.append(f"{mode}: {'OK' if found else '-'}")
        out.append(row)
        print(f"[{it['id']}] " + " | ".join(flags) + "  " + it["question"][:60])
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nEcrit : {OUT}")


if __name__ == "__main__":
    main()
