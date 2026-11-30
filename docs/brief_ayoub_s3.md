# Brief Ayoub — Séance 3 : évaluation Ragas et golden dataset

Rôle : **évaluation et chaîne complète** (critères 3 et 5 du barème, 7 points sur 20, plus la démo des métriques).
Pour la partie de Yasmine (hybride, reranker, `rag_engine.py`), voir [brief_yasmine_s3.md](brief_yasmine_s3.md).

Objectif : mesurer la qualité du système avec des chiffres, pas « au doigt mouillé ».

---

## Étape 0 — Le contrat avec Yasmine (5 min)

| Élément | Valeur proposée |
|---|---|
| Fonction à appeler | `retrieve(question, k=5)` dans `app/services/rag_engine.py` |
| Résultat | liste de dicts : `text`, `doc_id`, `page`, `category`, `score` |
| Branches | Toi : `feat/eval`. Yasmine : `feat/hybrid`. Aucun commit direct sur `main`. |

Yasmine te donne vite une version simple de `retrieve` (vecteurs seuls). Branche Ragas dessus dès le début ; le reranker s'ajoutera derrière sans changer ton code.

## Étape 1 — Décider du LLM (à faire en premier)

Ragas a besoin d'un LLM pour **générer les réponses** et pour **juger** (fidélité, pertinence). Sans LLM, pas de Faithfulness.

- Choisir : une API (clé personnelle) ou un modèle local.
- **La clé va dans `.env`, jamais dans Git.** Vérifie que `.env` est dans `.gitignore`.
- Les réponses doivent être **en français**, avec citation du document et de la page, à partir des passages anglais.
- Installer : `pip install ragas datasets`, puis mettre `requirements.txt` à jour.

## Étape 2 — Golden dataset

**Pourquoi :** un jeu de questions avec la réponse correcte connue sert de test de non-régression : si on change le système, on voit si ça baisse.

- Un triplet = `question`, `context` (le passage source exact), `ground_truth` (la bonne réponse).
- **5 triplets** pour la séance, vrais et vérifiés dans les PDF. Tu peux partir de tes 10 requêtes de `docs/benchmark_queries.md`.
- **15 triplets** à la fin, dans `data/benchmark_golden.json` (livrable séance 4).
- Les questions en français, les contextes en anglais (comme en vrai).

## Étape 3 — Calcul Ragas

- Pour chaque question : `retrieve` → LLM génère la réponse → on obtient (question, contexts, answer, ground_truth).
- Métriques :
  - **Faithfulness** (cible **≥ 0,85**) : la réponse n'invente rien par rapport aux passages. C'est la détection d'hallucinations.
  - **Answer Relevance** : la réponse répond bien à la question.
- Relever aussi le nombre de tokens envoyés au LLM (le jury demande souvent le budget de tokens).

## Étape 4 — `docs/fiche_evaluation_ia.md`

- Tableau des scores par question et la moyenne.
- Latence mesurée (te la donne Yasmine : retrieval < 200 ms, reranker < 150 ms).
- Analyse critique : quelles questions échouent, pourquoi, quelles limites. C'est ce que le jury note en « prise de recul ».
- Si le score est sous 0,85 : ne cache pas le résultat, explique-le.

## Étape 5 — Optionnel

Langfuse (observabilité) cité dans la masterclass : à ne faire que s'il reste du temps.

## Ta partie de la démo (4 min)

| Minute | Contenu | Qui |
|---|---|---|
| 1 | Logique dense + BM25 + RRF | Yasmine |
| 2 | Live : candidats avant / après reranker | Yasmine |
| 3 | Scores Ragas et latence mesurée | **Ayoub** |
| 4 | Questions : scalabilité, hallucinations, tokens | Les deux |

Réponses à préparer :
- **Que mesure Faithfulness ?** La part des affirmations de la réponse qui sont soutenues par les passages. Une affirmation sans source est une hallucination.
- **Pourquoi un golden dataset ?** Pour comparer avant / après chaque changement avec les mêmes questions.
- **Limite de Ragas ?** Il utilise un LLM comme juge : le juge peut se tromper, et 5 questions donnent un échantillon petit.

## Checklist

- [ ] LLM choisi, clé dans `.env` (hors Git)
- [ ] `ragas` et `datasets` installés, `requirements.txt` à jour
- [ ] 5 triplets vérifiés (puis 15 dans `data/benchmark_golden.json`)
- [ ] Faithfulness et Answer Relevance calculées
- [ ] `docs/fiche_evaluation_ia.md` rempli, avec l'analyse critique
- [ ] Démo répétée (minute 3)
