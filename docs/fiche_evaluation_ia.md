# Fiche d'évaluation IA — Séance 3 (Ragas)

## Méthode

- Golden dataset : 5 triplets (question, contexte, réponse attendue) dans `data/benchmark_golden.json`, tirés de 4 documents du corpus (CDC, Sphere, OMS).
- Chaîne évaluée : un LLM rédige la réponse en français, avec citation du document et de la page. Ragas note ensuite chaque réponse.
- Deux évaluations :
  1. **Passage du golden dataset** : le LLM reçoit le passage exact (mesure l'étape de réponse seule). Résultats dans `data/eval_results.json`.
  2. **Vraie recherche** : le LLM reçoit les 5 passages renvoyés par `retrieve()` de Yasmine (recherche hybride, reranker, collection `guides_bge`, bge-m3). Résultats dans `data/eval_results_retrieval.json`.
- LLM et juge : `gemini-3.5-flash-lite`. Embeddings pour Answer Relevance : `gemini-embedding-001`. Ragas 0.4.4.
- Un premier essai sur 2 questions avec `gemini-3.8-flash` (Faithfulness 1,0 ; Answer Relevance 0,956) a été interrompu par la limite quotidienne du plan gratuit (20 requêtes par jour et par modèle). Ses résultats ne figurent pas dans les tableaux.
- Le même modèle écrit les réponses et les juge.

## Scores : passage du golden dataset

| # | Question | Faithfulness | Answer Relevance | Tokens (génération) |
|---|---|---|---|---|
| 1 | Comment rendre l'eau potable en urgence ? | 1.00 | 0.926 | 568 |
| 2 | Combien de gouttes de Javel pour 1 gallon ? | 1.00 | 0.828 | 260 |
| 3 | Combien de temps la nourriture reste-t-elle sûre sans électricité ? | 1.00 | 0.916 | 323 |
| 4 | Quantité minimale d'eau par personne et par jour ? | 1.00 (1er essai : 0.00) | 0.904 | 169 |
| 5 | Étapes du contrôle d'une épidémie ? | 1.00 | 1.000 | 235 |
| | **Moyenne** | **1.000** (1er essai : 0.800) | **0.915** | **1 555 au total** |

## Scores : vraie recherche (recherche hybride + reranker)

| # | Faithfulness | Answer Relevance | Tokens | Retrieval (ms) | Bon document dans le Top-5 |
|---|---|---|---|---|---|
| 1 | 1.00 | 0.894 | 1 501 | 29 044 | oui |
| 2 | 1.00 | 0.898 | 1 540 | 16 882 | oui |
| 3 | 1.00 | 0.901 | 1 453 | 5 759 | oui |
| 4 | 1.00 | 0.939 | 1 486 | 9 733 | oui |
| 5 | 1.00 | 0.898 | 1 796 | 9 449 | oui |
| **Moyenne** | **1.000** | **0.906** | **7 776 au total** | | **5 sur 5** |

Objectif Faithfulness : ≥ 0,85. Atteint dans la vraie recherche (1,000). Dans l'évaluation avec le passage du golden dataset, le premier essai donnait 0,800 à cause de la question 4 (voir l'analyse), puis 1,000 après une seconde exécution de cette question seule.

## Comparaison

| | Passage du golden | Vraie recherche |
|---|---|---|
| Faithfulness (moyenne) | 1,000 (1er essai : 0,800) | 1,000 |
| Answer Relevance (moyenne) | 0,915 | 0,906 |
| Tokens envoyés pour 5 questions | 1 555 | 7 776 (environ 5 fois plus) |

La recherche retrouve le bon document pour les 5 questions, y compris pour les deux gros documents (Sphere, 458 pages ; OMS, 301 pages). Le coût en tokens est environ cinq fois plus élevé, car le LLM lit 5 passages au lieu d'un seul.

## Latence

- Génération de la réponse par le LLM avec un seul passage : 0,7 à 1,5 s par question (mesurée).
- Retrieval