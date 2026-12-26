import os, sys, json, time, asyncio
from dotenv import load_dotenv
from openai import OpenAI, AsyncOpenAI
from ragas.llms import llm_factory
from ragas.embeddings import OpenAIEmbeddings
from ragas.metrics.collections import Faithfulness, AnswerRelevancy

load_dotenv()
BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
API_KEY = os.environ["LLM_API_KEY"]
MODEL = os.environ["LLM_MODEL"]
EMBED_MODEL = os.environ.get("EMBED_MODEL", "")
RESULTS = "data/eval_results.json"

# Usage :
#   python scripts\eval_ragas.py            -> les 5 questions
#   python scripts\eval_ragas.py 4 5        -> seulement les questions 4 et 5
#   python scripts\eval_ragas.py missing    -> seulement celles pas encore notées
#   python scripts\eval_ragas.py retrieve [dense|hybrid|rerank] [ids | missing]
#       -> les passages viennent de retrieve() au lieu du golden dataset (rerank par défaut)
ARGS = sys.argv[1:]
MODE = None
if ARGS[:1] == ["retrieve"]:
    ARGS = ARGS[1:]
    MODE = ARGS.pop(0) if ARGS[:1] and ARGS[0] in ("dense", "hybrid", "rerank") else "rerank"
    RESULTS = f"data/eval_results_retrieval_{MODE}.json"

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


def generate_answer(question, contexts, doc_id=None, page=None):
    """The LLM answers in French, only from the passages, and cites the source."""
    passages = "\n\n".join(contexts)
    prompt = (
        "Tu es un assistant de gestion de crise. Réponds en français, "
        "uniquement à partir des passages ci-dessous. Si la réponse n'y est pas, "
        "dis-le. Termine par la source au format (document, page).\n\n"
        f"Passages :\n{passages}\n\n"
        f"{f'Source : ({doc_id}, p. {page})' if doc_id else ''}\n\n"
        f"Question : {question}"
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

    engine = None
    if MODE:
        sys.path.insert(0, os.getcwd())
        from app.services.rag_engine import RagEngine
        # modèle explicite : EMBED_MODEL du .env désigne les embeddings de Ragas
        engine = RagEngine(embed_model="BAAI/bge-m3")

    rows = []
    for it in items:
        if engine:
            found = engine.retrieve(it["question"], k=5, mode=MODE)
            # chaque passage porte sa propre source, pour que la citation soit vraie
            contexts = [f"({p['doc_id']}, p. {p['page']}) {p['text']}" for p in found]
            doc_id, page = None, None
            hit = any(p["doc_id"] == it["doc_id"] and p["page"] == it["page"] for p in found)
        else:
            contexts, doc_id, page, hit = [it["context"]], it["doc_id"], it["page"], None

        t0 = time.time()
        try:
            answer, tokens = generate_answer(it["question"], contexts, doc_id, page)
        except Exception as e:
            print(f"Question {it['id']} : génération échouée -> {e}")
            continue
        latency = round(time.time() - t0, 2)

        row = {"id": it["id"], "question": it["question"], "answer": answer,
               "model": MODEL, "tokens": tokens, "latency_s": latency,
               "faithfulness": None, "answer_relevancy": None,
               "mode": MODE or "golden", "expected_page_found": hit}
        try:
            r = await faith.ascore(user_input=it["question"], response=answer,
                                   retrieved_contexts=contexts)
            row["faithfulness"] = round(value(r), 3)
            if relevancy:
                r = await relevancy.ascore(user_input=it["question"], response=answer)
                row["answer_relevancy"] = round(value(r), 3)
        except Exception as e:
            print(f"Question {it['id']} : erreur Ragas -> {e}")
        rows.append(row)
        print(f"[{it['id']}] faith={row['faithfulness']} "
              f"rel={row['answer_relevancy']} tokens={tokens}")
        time.sleep(5)  # pause pour éviter l'erreur 429 (limite de requêtes)

    # fusionne avec les résultats déjà sauvegardés (par id)
    good = [r for r in rows if r["faithfulness"] is not None]
    new_ids = {r["id"] for r in good}
    merged = sorted([r for r in load_old() if r["id"] not in new_ids] + good,
                    key=lambda r: r["id"])
    with open(RESULTS, "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)

    for key in ("faithfulness", "answer_relevancy"):
        vals = [r[key] for r in merged if r[key] is not None]
        if vals:
            print(f"Moyenne {key} ({len(vals)} questions) : "
                  f"{sum(vals) / len(vals):.3f}")
    print("Tokens total :", sum(r["tokens"] for r in merged))

asyncio.run(main())