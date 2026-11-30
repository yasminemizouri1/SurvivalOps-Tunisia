# Brief Yasmine — Séance 3 : moteur RAG hybride + reranker

Rôle : **moteur de recherche** (critères 1 et 2 du barème, 10 points sur 20).
Pour la partie d'Ayoub (évaluation Ragas, golden dataset), voir [brief_ayoub_s3.md](brief_ayoub_s3.md).

Objectif : question (français) → Top-20 hybride (vecteurs + BM25 + RRF) → Top-5 après reranker.

---

## Étape 0 — Le contrat avec Ayoub (5 min)

| Élément | Valeur proposée |
|---|---|
| Fonction | `retrieve(question: str, k: int = 5) -> list[dict]` dans `app/services/rag_engine.py` |
| Contenu d'un résultat | `text`, `doc_id`, `page`, `category`, `score` |
| Collection | `guides_bge` (modèle `BAAI/bge-m3`) |
| Branches | Toi : `feat/hybrid`. Ayoub : `feat/eval`. Aucun commit direct sur `main`. |

Donne vite à Ayoub une **première version simple** (vecteurs seuls) de `retrieve` : il pourra brancher Ragas sans attendre le reranker.

## Étape 1 — Préparer (avant la séance)

- Fusionner les PR de la séance 2 dans `main` (requirements.txt : garder les deux versions).
- Récupérer le template `rag_hybrid_poc.py` donné par le prof et partir de lui.
- `pip install rank_bm25` (et ajouter la ligne à requirements.txt).
- Tester le reranker une fois, pour connaître sa vitesse sur ta machine :
  ```python
  from sentence_transformers import CrossEncoder
  rr = CrossEncoder("BAAI/bge-reranker-base")
  print(rr.predict([("water treatment", "Boil water for one minute.")]))
  ```

## Étape 2 — Reranker (15 min)

**Pourquoi :** la recherche vectorielle compare deux vecteurs calculés séparément (bi-encoder). Le cross-encoder lit **la question et le passage ensemble**, mot à mot : plus précis, mais plus lent. On ne l'applique donc qu'aux 20 meilleurs candidats.

- Tester sur une paire fixe (question, passage).
- Mesurer le temps pour 20 paires. Cible : **< 150 ms**. Si c'est trop lent : 10 candidats au lieu de 20, ou un reranker plus léger. Note le chiffre : c'est le sujet des questions du jury.

## Étape 3 — BM25 + fusion RRF (20 min)

**Pourquoi :** le vecteur trouve le **sens** ; BM25 trouve les **mots exacts** (sigles, chiffres, noms). Ils se complètent.

- Construire l'index BM25 sur le texte des 3 556 morceaux (lis-les depuis Qdrant, ou garde-les en mémoire).
- **Problème de langue :** BM25 compare des mots exacts, donc « eau » ne trouve pas « water ». Traduire la question en anglais avant le BM25 (un appel au LLM, ou une traduction simple). Le vecteur garde la question d'origine.
- RRF : `score(d) = 1/(60 + rang_dense) + 1/(60 + rang_sparse)`. Les rangs sont comparables, pas les scores : c'est pour cela qu'il n'y a pas de biais d'échelle. Prépare une phrase sur la constante 60 : elle évite qu'un seul 1er rang écrase tout.
- Vérifier : le Top-5 hybride est-il meilleur que le Top-5 vectoriel seul ?

## Étape 4 — `app/services/rag_engine.py`

- Une fonction `retrieve`, qui enchaîne : encodage, Top-20 vecteurs, Top-20 BM25, RRF, reranker, Top-5.
- Mesurer et afficher la latence de chaque étape (retrieval < 200 ms au total).
- Un test simple qui vérifie la forme du résultat. C'est un livrable de la séance 4.

## Étape 5 — Relancer le benchmark Recall@5

Avec `scripts/benchmark.py` adapté : vecteurs seuls, hybride, hybride + reranker. Tableau dans `docs/`. Cible du backlog : 0,80.

## Étape 6 — Préparer l'exemple « avant / après »

Cherche **une question** où le Top-5 vectoriel met un mauvais passage en tête et où le reranker le remplace par le bon. Note-la : c'est le moment fort de la démo.

## Ta partie de la démo (4 min)

| Minute | Contenu | Qui |
|---|---|---|
| 1 | Logique dense + BM25 + RRF | **Yasmine** |
| 2 | Live : candidats avant / après reranker | **Yasmine** |
| 3 | Scores Ragas et latence | Ayoub |
| 4 | Questions : scalabilité, hallucinations, tokens | Les deux |

Réponses à préparer :
- **Pourquoi deux étapes (Top-20 puis Top-5) ?** Le cross-encoder est précis mais cher : on ne l'applique qu'à peu de candidats.
- **Pourquoi RRF plutôt qu'additionner les scores ?** Les scores dense et BM25 n'ont pas la même échelle ; les rangs, si.
- **Limite ?** Latence du reranker sur CPU ; BM25 dépend de la traduction de la question.

## Checklist

- [ ] PR séance 2 fusionnées dans `main`
- [ ] Reranker chargé, temps mesuré
- [ ] BM25 + RRF, Top-5 comparé aux vecteurs seuls
- [ ] `rag_engine.py` avec `retrieve` et test
- [ ] Benchmark Recall@5 : vecteurs / hybride / hybride + reranker
- [ ] Exemple avant / après noté
- [ ] Démo répétée (minutes 1 et 2)
