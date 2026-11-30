import re
import time

from qdrant_client import QdrantClient
from rank_bm25 import BM25Okapi

client = QdrantClient(url="http://localhost:6333", check_compatibility=False)
points, offset = [], None
while True:
    batch, offset = client.scroll("guides_bge", limit=512, offset=offset,
                                  with_payload=True, with_vectors=False)
    points += batch
    if offset is None:
        break

tok = lambda s: re.findall(r"\w+", s.lower())
t = time.perf_counter()
bm25 = BM25Okapi([tok(p.payload["text"]) for p in points])
print(len(points), "chunks, index en", round(time.perf_counter() - t, 1), "s")

for question in ("how to treat water with chlorine bleach drops",
                 "comment traiter eau avec des gouttes de javel"):
    scores = bm25.get_scores(tok(question))
    top = sorted(range(len(points)), key=lambda i: scores[i], reverse=True)[:3]
    print("\n" + question)
    for i in top:
        print(" ", round(scores[i], 1), points[i].payload["doc_id"], "p.", points[i].payload["page"])
