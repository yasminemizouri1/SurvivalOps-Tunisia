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

## Qualité de la recherche (mesures de Yasmine, 10 requêtes)

| Mode | Recall@5 (doc + page) | Recall@5 (doc seul) | MRR@5 |
|---|---|---|---|
| Vecteurs seuls | 0,70 | 0,90 | 0,53 |
| Hybride (vecteurs + BM25 + RRF) | 0,90 | 1,00 | 0,63 |
| Hybride + reranker | 0,90 | 1,00 | 0,54 |

Le MRR a été calculé à la main par Yasmine à partir du tableau détaillé. Sur nos 5 questions, la page prévue est dans le Top-5 pour 3 questions en vecteurs seuls, 4 en hybride et 4 avec reranker. La question 4 (eau minimale par personne) n'est trouvée par aucun mode : le bon document est trouvé, mais pas la bonne page.

## Latence

Mesures de Yasmine (`docs/benchmark_s3.md`, CPU d'ordinateur portable, sans GPU), moyenne sur 10 requêtes :

| Mode | Temps moyen |
|---|---|
| Vecteurs seuls | 290 ms |
| Hybride (vecteurs + BM25 + RRF) | 904 ms |
| Hybride + reranker | 5 646 ms |

Détail d'une requête : vecteurs 260 à 370 ms, traduction de la question environ 500 ms, BM25 + RRF environ 20 ms, reranker 3,3 à 3,9 s pour 10 candidats. Les cibles (retrieval < 200 ms, reranker < 150 ms) ne sont pas atteintes : `bge-reranker-base` coûte environ 330 ms par paire sur ce processeur. Le reranker traite 10 candidats et non 20 (20 prenaient 6,6 s).

Nos propres mesures (mode reranker, 5 questions) : de 5,8 s à 29 s par question, du même ordre que la moyenne de 5,6 s de Yasmine, avec des premiers appels plus lents (chargement des modèles). Génération du LLM avec un seul passage : 0,7 à 1,5 s.

## Analyse critique

**Question 4 (passage du golden : Faithfulness 0,0 puis 1,0).** La réponse (« 15 litres par personne et par jour ») reprend mot pour mot le passage Sphere : « Minimum of 15 litres per person per day ». Le premier essai a donné 0,0, mais une seconde exécution de la même question a donné 1,0. Le juge n'est donc pas stable : un même contenu a reçu deux notes opposées. Cause probable : le passage est une liste de fragments (« par ménage », « selon le contexte »), que le juge peut interpréter différemment d'une exécution à l'autre. Nous n'avons relancé que cette question (celle dont le score contredisait la lecture du passage), pas les quatre autres : la moyenne de 1,000 est donc à lire avec cette réserve.

**Question 4 avec la vraie recherche.** Elle obtient une Faithfulness de 1,0 alors que la page prévue n'est pas dans le Top-5 : la fidélité mesure l'accord avec les passages lus, pas la justesse par rapport à la page attendue.

**Vraie recherche.** Les 5 questions obtiennent une Faithfulness de 1,0 : les réponses restent fidèles aux passages retrouvés. La meilleure Answer Relevance est la question 4 (0,939), les autres sont proches de 0,90. Une Faithfulness parfaite ne prouve pas que la réponse est juste : elle prouve qu'elle est soutenue par les passages lus. Nous n'avons pas mesuré la justesse par rapport à la réponse attendue du golden dataset.

**Reranker.** Il n'améliore pas le Recall sur les 10 requêtes (0,90, comme l'hybride) : 2 questions sont améliorées, 4 ont un rang moins bon. Notre benchmark n'accepte qu'une page par question alors que plusieurs passages peuvent répondre, il est donc sévère pour lui. Ces jugements viennent des débuts de passages, pas d'une lecture complète.

**Answer Relevance.** Dans l'évaluation avec le passage du golden, la plus basse est la question 2 (0,828) : la réponse est correcte, mais elle ajoute le cas de l'eau trouble.

**Question 5 (passage du golden).** Le contexte ne contient que les titres des cinq étapes, sans explication. Les scores parfaits y sont faciles à obtenir.

## Limites

- Échantillon très petit (5 questions pour Ragas, 10 pour le Recall ; 15 triplets prévus en séance 4) : les moyennes bougent beaucoup avec une seule question.
- Le même modèle écrit et juge, et un juge léger peut se tromper (voir question 4).
- Instabilité du juge : un même contenu a reçu 0,0 puis 1,0. Pour un résultat solide, il faudrait répéter chaque évaluation plusieurs fois.
- Le critère « bon document dans le Top-5 » vérifie le document, pas la page.
- Le benchmark du Recall n'accepte qu'une page par question, et le MRR a été calculé à la main.
- Aucune métrique de justesse par rapport à la réponse attendue (`ground_truth`) : seules la fidélité aux passages et la pertinence sont mesurées.
- Les tokens comptés sont ceux de la génération seule, sans les appels du juge.
- Plan gratuit : la limite quotidienne de requêtes impose de lancer l'évaluation par petits lots.
- Latences mesurées sur un CPU d'ordinateur portable sans GPU : elles ne représentent pas un déploiement avec GPU ou avec un modèle allégé, ce qui n'a pas été testé.