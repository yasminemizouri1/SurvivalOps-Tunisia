# Benchmark Recall@5 : séance 3 (hybride + reranker)

10 requêtes (docs/benchmark_queries.md), collection guides_bge, modèle BAAI/bge-m3, reranker BAAI/bge-reranker-base (10 candidats), traduction fr→en par opus-mt pour BM25.

| Mode | Recall@5 (doc + page) | Recall@5 (doc seul) | Temps moyen par requête |
|---|---|---|---|
| Vecteurs seuls | 0.70 (7/10) | 0.90 (9/10) | 290 ms |
| Hybride (vecteurs + BM25 + RRF) | 0.90 (9/10) | 1.00 (10/10) | 904 ms |
| Hybride + reranker | 0.90 (9/10) | 1.00 (10/10) | 5646 ms |

## Détail (rang du premier bon résultat, « doc N » = bon document mais mauvaise page, « - » = absent)

| # | Question | Vecteurs seuls | Hybride (vecteurs + BM25 + RRF) | Hybride + reranker |
|---|---|---|---|---|
| 1 | Comment rendre l'eau potable en urgence ? | 1 | 1 | 1 |
| 2 | Combien de gouttes d'eau de Javel pour 1 gallon ? | - | 3 | 4 |
| 3 | Combien de temps la nourriture reste-t-elle sûre dans un frigo sans électricité ? | 3 | 2 | 2 |
| 4 | Quelle quantité minimale d'eau par personne et par jour ? | doc 1 | doc 1 | doc 1 |
| 5 | Que mettre dans un kit d'urgence ? | 1 | 2 | 1 |
| 6 | Comment nettoyer sa maison après une inondation ? | 1 | 2 | 2 |
| 7 | Quelles sont les étapes du contrôle d'une épidémie en situation d'urgence ? | 2 | 2 | 1 |
| 8 | Qu'est-ce qu'une équipe médicale d'urgence (EMT) de type 1 ? | 1 | 1 | 2 |
| 9 | Comment préparer un plan d'urgence pour une personne âgée ? | doc 1 | 1 | 3 |
| 10 | Comment éviter l'intoxication au monoxyde de carbone pendant une panne de courant ? | 2 | 1 | 3 |
