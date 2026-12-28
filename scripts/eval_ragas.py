import asyncio
import json
import os
import sys
import time

from dotenv import load_dotenv
from openai import AsyncOpenAI, OpenAI
from ragas.embeddings import OpenAIEmbeddings
from ragas.llms import llm_factory
from ragas.metrics.collections import AnswerRelevancy, Faithfulness

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()
BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
API_KEY = os.environ["LLM_API_KEY"]
MODEL = os.environ["LLM_MODEL"]
EMBED_MODEL = os.environ.get("EMBED_MODEL", "")

# Usage :
#   python scripts\eval_ragas.py                    -> 5 questions, passage du golden
#   python scripts\eval_ragas.py retrieve 1         -> question 1 avec la vraie recherche
#   python scripts\eval_ragas.py retrieve missing   -> celles pas encore notées
ARGS = sys.argv[1:]
USE_RETRIEVE = "retrieve" in ARGS
ARGS = [a for a in ARGS if a != "retrieve"]
RESULTS = "data/eval_results_retrieval.json" if USE_RETRIEVE else "data/eval_results.json"

sync_client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=120, max_retries=4)
async_client = AsyncOpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=120, max_retries=4)

judge = llm_factory(MODEL, client=async_client, max_tokens=4096)
faith = Faithfulness(llm=judge)
relevancy = None
if EMBED_MODEL:
    emb = OpenAIEmbeddings(client=async_client, model=EMBED_MODEL)
    relevancy = AnswerRelevancy(llm=judge, embeddings=emb)
else:
    print("EMBED_MODEL vide : seule la Faithfulness sera calculée.")

engine = None
if USE_RETRIEVE:
    from app.services.rag_engine import RagEngine

    engine = RagEngine(embed_model="BAAI/bge-m3")
    engine.retrieve("eau potable", k=5)  # appel de chauffe, non mesuré


def generate_answer(question, passages):
    """passages = liste de (texte, doc_id, page). Réponse en français, avec sources."""
    block = "\n\n".join(f"[{d}, p. {p}]\n{t}" for t, d, p in passages)
    prompt = (
        "Tu es un assistant de gestion de crise. Réponds en français, "
        "uniquement à partir des passages ci-dessous. Si la réponse n'y est pas, "
        "dis-le. Termine par la source au format (document, page), "
        "en citant le passage que tu as utilisé.\n\n"
        f"Passages :\n{block}\n\nQuestion : {question}"
    )
    resp = sync_client.chat.completions.create(
        model=MODEL, messages=[{"role": "user", "content": prompt}]
    )
    return resp.choices[0].message.content, resp.usage.total_tokens


def value(result):
    return float(result.value) if hasattr(result, "value") else float(result)


def load_old():
    if os.path.exists(RESULTS):
        with open(RESULTS, encoding="utf-8") as f:
            return json.load(f)
    return []


async def main():
    with open("data/benchmark_golden.json", encoding="utf-8") as f:
        items = json.load(f)

    if ARGS == ["missing"]:
        done = {r["id"] for r in load_old() if r.get("faithfulness") is not None}
        items = [it for it in items if it["id"] not in done]
    elif ARGS:
        ids = [int(a) for a in ARGS]
        items = [it for it in items if it["id"] in ids]

    if not items:
        print("Rien à faire : toutes les questions demandées sont déjà notées.")
        return

    rows = []
    for it in items:
        retrieval_ms, hit, sources = None, None, None
        if USE_RETRIEVE:
            t = time.time()
            res = engine.retrieve(it["question"], k=5)
            retrieval_ms = round((time.time() - t) * 1000)
            passages = [(r["text"], r.get("doc_id"), r.get("page")) for r in res]
            sources = [f"{r.get('doc_id')} p.{r.get('page')}" for r in res]
            hit = any(r.get("doc_id") == it["doc_id"] for r in res)
        else:
            passages = [(it["context"], it["doc_id"], it["page"])]
        contexts = [p[0] for p in passages]

        t0 = time.time()
        try:
            answer, tokens = generate_answer(it["question"], passages)
        except Exception as e:
            print(f"Question {it['id']} : génération échouée -> {e}")
            continue
        latency = round(time.time() - t0, 2)

        row = {
            "id": it["id"],
            "question": it["question"],
            "answer": answer,
            "model": MODEL,
            "mode": "retrieve" if USE_RETRIEVE else "golden",
            "retrieval_ms": retrieval_ms,
            "right_doc_in_top5": hit,
            "sources": sources,
            "tokens": tokens,
            "latency_s": latency,
            "faithfulness": None,
            "answer_relevancy": None,
        }
        try:
            r = await faith.ascore(
                user_input=it["question"], response=answer, retrieved_contexts=contexts
            )
            row["faithfulness"] = round(value(r), 3)
            if relevancy:
                r = await relevancy.ascore(user_input=it["question"], response=answer)
                row["answer_relevancy"] = round(value(r), 3)
        except Exception as e:
            print(f"Question {it['id']} : erreur Ragas -> {e}")
        rows.append(row)
        print(
            f"[{it['id']}] faith={row['faithfulness']} "
            f"rel={row['answer_relevancy']} tokens={tokens} "
            f"retrieval_ms={retrieval_ms} bon_doc={hit}"
        )
        time.sleep(5)  # pause pour éviter l'erreur 429

    good = [r for r in rows if r["faithfulness"] is not None]
    new_ids = {r["id"] for r in good}
    merged = sorted([r for r in load_old() if r["id"] not in new_ids] + good, key=lambda r: r["id"])
    with open(RESULTS, "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)

    for key in ("faithfulness", "answer_relevancy"):
        vals = [r[key] for r in merged if r[key] is not None]
        if vals:
            print(f"Moyenne {key} ({len(vals)} questions) : {sum(vals) / len(vals):.3f}")
    print("Tokens total :", sum(r["tokens"] for r in merged))


asyncio.run(main())
