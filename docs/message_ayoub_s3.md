# Pour Ayoub : ce qu'il reste à faire (Séance 3)

Salut Ayoub. Mon moteur de recherche est prêt, et ta partie évaluation aussi sur 5 questions. Voici ce qu'il faut encore pour que l'ensemble tienne devant le jury et soit livrable sur `main`.

## 1. Où est mon travail

Branche **`feat/hybrid`** (j'y ai fusionné ta branche `feat/eval`, le seul conflit était `requirements.txt`, résolu). Fichiers utiles :

| Fichier | Rôle |
|---|---|
| `app/services/rag_engine.py` | Le moteur : vecteurs + BM25 + RRF + reranker |
| `scripts/demo_hybrid.py` | Compare le Top-5 avant / après reranker |
| `scripts/benchmark_hybrid.py` | Recall@5 des trois modes |
| `docs/benchmark_s3.md` | Résultats du benchmark |

Pour la récupérer (sans fusionner dans ta branche) :

```powershell
git fetch origin
git switch feat/hybrid
pip install -r requirements.txt
```

## 2. Brancher mon moteur dans ton script Ragas (priorité)

Ton `eval_ragas.py` donne au LLM le contexte du golden dataset. Il faut lui donner **les passages que trouve ma recherche**, sinon on ne mesure pas notre système (c'est aussi ce que dit ta fiche, section « Limites »).

```python
from app.services.rag_engine import RagEngine

engine = RagEngine(embed_model="BAAI/bge-m3")   # UNE seule fois : 3 modèles, environ 1 minute
...
contexts = [p["text"] for p in engine.retrieve(it["question"], k=5)]
```

**Attention : ne retire pas `embed_model="BAAI/bge-m3"`.** Ton `.env` contient `EMBED_MODEL=gemini-embedding-001` (pour les embeddings de Ragas). Mon moteur lit aussi la variable `EMBED_MODEL` : sans l'argument explicite, `load_dotenv()` lui ferait chercher un modèle Gemini en local et ça planterait. Les vecteurs de la collection `guides_bge` sont des vecteurs bge-m3 (1 024 dimensions) : il faut le même modèle pour la question.

- Modes possibles : `mode="dense"` (vecteurs seuls), `"hybrid"`, `"rerank"` (par défaut).
- `engine.last_timings` donne la durée de chaque étape en ms.
- **Mémoire** : le moteur charge bge-m3, le reranker et le traducteur. Ferme le navigateur avant, sinon Windows peut dire « paging file too small ».
- **Qdrant** : il faut la collection `guides_bge` (3 556 points) **sur ta machine**. Vérifie :

```powershell
python -c "from qdrant_client import QdrantClient; c = QdrantClient(url='http://localhost:6333', check_compatibility=False); print([(x.name, c.count(x.name).count) for x in c.get_collections().collections])"
```

Si `guides_bge` n'y est pas, dis-le-moi : le plus simple est que je lance le moteur chez moi sur tes questions et que je t'envoie les passages en JSON.

- **Quota Gemini** : 20 requêtes par jour et par modèle. Commence par 3 questions.

## 3. Compléter la latence dans ta fiche

Tes deux lignes « à compléter avec Yasmine ». Mesures sur mon CPU (moyenne des 10 requêtes du benchmark) :

| Étape | Temps |
|---|---|
| Vecteurs seuls | 290 ms |
| Hybride (traduction + BM25 + RRF) | 904 ms |
| Hybride + reranker (10 candidats) | 5 646 ms |
| Détail d'une requête | vecteurs 260 à 370 ms, traduction environ 500 ms, BM25 + RRF environ 20 ms, reranker 3,3 à 3,9 s |

**Les cibles ne sont pas atteintes** (retrieval < 200 ms, reranker < 150 ms). Cause : processeur portable sans GPU, 330 ms par paire pour `bge-reranker-base`. Écris-le tel quel, avec la cause.

Résultats Recall@5 sur les 10 requêtes : vecteurs 0,70, hybride 0,90, hybride + reranker 0,90. Le gain vient de l'hybride. Le reranker ne gagne pas de Recall et dégrade une question (Q8).

À préciser aussi dans la fiche : mon reranker traite **10 candidats**, pas 20 comme dans la consigne (20 prendrait 6,6 s chez moi).

## 4. Les 10 triplets manquants (15 en tout)

Avant la séance 4, dans `data/benchmark_golden.json` :

- Des **vraies** questions dont tu as vérifié la réponse dans le PDF (page notée).
- Mélange des catégories : `ready_gov`, `cdc`, `oms`, `sphere`.
- Questions en français, contextes en anglais, comme en situation réelle.
- Idéalement quelques questions où le bon passage n'est pas évident, pour que le reranker serve à quelque chose.
- Garde la question 4 (Faithfulness 0,0 puis 1,0) : c'est un bon exemple d'instabilité du juge.

## 5. Ta partie de la démo (minute 3, 4 minutes en tout)

| Minute | Contenu | Qui |
|---|---|---|
| 1 | Logique dense + BM25 + RRF | Yasmine |
| 2 | Live : candidats avant / après reranker | Yasmine |
| 3 | Scores Ragas (Faithfulness, Relevance) et latence mesurée | **Ayoub** |
| 4 | Questions : scalabilité, hallucinations, budget de tokens | Les deux |

Sois prêt à dire : la Faithfulness moyenne de 1,000 vient d'une **seconde exécution** de la question 4 (premier essai 0,800, sous l'objectif de 0,85) ; le même modèle écrit et juge ; 5 questions, c'est peu.

## 6. Git

Quand ton script marche avec `retrieve()` : commit sur **ta** branche, puis on ouvre les PR **l'une après l'autre** vers `main` (`feat/hybrid` d'abord, puis `feat/eval`), pour éviter un nouveau conflit sur `requirements.txt`. Aucun commit direct sur `main`, et jamais de clé dans Git (`.env` seulement).

## Récapitulatif

| À faire | Quand |
|---|---|
| Brancher `retrieve()` dans Ragas (3 questions minimum) | Aujourd'hui |
| Remplir la latence dans la fiche | Aujourd'hui |
| Préparer ta minute 3 | Aujourd'hui |
| 10 triplets de plus (15 en tout) | Avant la séance 4 |
| PR vers `main`, une après l'autre | Avant la séance 4 |
