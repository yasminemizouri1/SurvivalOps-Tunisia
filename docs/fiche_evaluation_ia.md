# Fiche d'évaluation IA — Séance 3 (Ragas)

## Méthode

- Golden dataset : 5 triplets (question, contexte, réponse attendue) dans `data/benchmark_golden.json`, tirés de 4 documents du corpus (CDC, Sphere, OMS).
- Chaîne évaluée : un LLM rédige la réponse en français, avec citation du document et de la page, à partir du passage fourni. Ragas note ensuite chaque réponse.
- LLM et juge : `gemini-3.5-flash-lite` pour les 5 questions. Embeddings pour Answer Relevance : `gemini-embedding-001`. Ragas 0.4.4.
- Un premier essai sur 2 questions avec `gemini-3.8-flash` (Faithfulness 1,0 ; Answer Relevance 0,956) a été interrompu par la limite quotidienne du plan gratuit (20 requêtes par jour et par modèle). Ses résultats ne figurent pas dans le tableau.
- Le même modèle écrit les réponses et les juge.

## Scores

| # | Question | Faithfulness | Answer Relevance | Tokens (génération) |
|---|---|---|---|---|
| 1 | Comment rendre l'eau potable en urgence ? | 1.00 | 0.926 | 568 |
| 2 | Combien de gouttes de Javel pour 1 gallon ? | 1.00 | 0.828 | 260 |
| 3 | Combien de temps la nourriture reste-t-elle sûre sans électricité ? | 1.00 | 0.916 | 323 |
| 4 | Quantité minimale d'eau par personne et par jour ? | 1.00 (1er essai : 0.00) | 0.904 | 169 |
| 5 | Étapes du contrôle d'une épidémie ? | 1.00 | 1.000 | 235 |
| | **Moyenne** | **1.000** (1er essai : 0.800) | **0.915** | **1 555 au total** |

Objectif Faithfulness : ≥ 0,85. Au premier essai la moyenne était de 0,800, sous l'objectif, à cause de la question 4. Après une seconde exécution de cette question seule, la moyenne est de 1,000.

## Latence

- Génération de la réponse par le LLM : 0,7 à 1,5 s par question (mesurée).
- Retrieval vectoriel seul : 290 ms en moyenne (objectif < 200 ms, non atteint).
- Retrieval hybride (traduction + BM25 + RRF) : 904 ms en moyenne (non atteint). La traduction locale prend environ 500 ms.
- Reranker `BAAI/bge-reranker-base` : 3,3 à 3,9 s pour 10 candidats (objectif < 150 ms, non atteint), 6,6 s pour 20. Total hybride + reranker : 5 646 ms en moyenne.
- Cause : processeur portable sans GPU, environ 330 ms par paire. Le reranker traite donc 10 candidats au lieu des 20 de la consigne.

## Retrieval : Recall@5 (10 requêtes de `benchmark_queries.md`)

| Mode | Doc + page | Doc seul | MRR@5 |
|---|---|---|---|
| Vecteurs seuls | 0,70 | 0,90 | 0,53 |
| Hybride (vecteurs + BM25 + RRF) | 0,90 | 1,00 | 0,63 |
| Hybride + reranker | 0,90 | 1,00 | 0,54 |

Le gain vient de l'hybride. Le reranker ne gagne pas de Recall et classe moins bien en moyenne. Le benchmark n'accepte qu'une page par question, ce qui peut le pénaliser quand plusieurs passages répondent.

## Analyse critique

**Question 4 (Faithfulness 0,0 puis 1,0).** La réponse (« 15 litres par personne et par jour ») reprend mot pour mot le passage Sphere : « Minimum of 15 litres per person per day ». Le premier essai a donné 0,0, mais une seconde exécution de la même question a donné 1,0, sans aucun changement de la réponse attendue. Le juge n'est donc pas stable : un même contenu a reçu deux notes opposées. Cause probable : le passage est une liste de fragments (« par ménage », « selon le contexte »), que le juge peut interpréter différemment d'une exécution à l'autre. Nous n'avons relancé que cette question (celle dont le score contredisait la lecture du passage), pas les quatre autres : la moyenne de 1,000 est donc à lire avec cette réserve, et le score du premier essai est conservé ci-dessus.

**Answer Relevance.** La plus basse est la question 2 (0,828) : la réponse est correcte, mais elle ajoute le cas de l'eau trouble, ce qui peut l'éloigner un peu de la question posée.

**Question 5.** Le contexte ne contient que les titres des cinq étapes, sans explication. Les scores parfaits sont donc faciles à obtenir et ne prouvent pas grand-chose.

## Limites

- Échantillon très petit : le golden dataset compte 15 triplets, mais seuls les 5 premiers sont évalués.
- Le même modèle écrit et juge, et un juge léger peut se tromper (voir question 4).
- Instabilité du juge : un même contenu a reçu 0,0 puis 1,0 (question 4). Avec 5 questions et un seul passage de juge, une moyenne peut varier fortement. Pour un résultat solide, il faudrait répéter chaque évaluation plusieurs fois.
- Le contexte vient directement du golden dataset, pas de la recherche : cette évaluation mesure l'étape de réponse, pas le retrieval. Le script accepte maintenant `retrieve` pour utiliser la vraie recherche ; les scores ci-dessus n'ont pas encore été refaits ainsi.
- Les tokens comptés sont ceux de la génération seule, sans les appels du juge.
- Plan gratuit : la limite quotidienne de requêtes impose de lancer l'évaluation par petits lots.