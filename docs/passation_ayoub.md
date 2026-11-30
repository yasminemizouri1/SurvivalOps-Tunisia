# Passation à Ayoub : tout pour continuer la Séance 3

Yasmine ne peut pas continuer. Ce document dit **où est tout**, **comment le faire tourner chez toi**, **ce qu'il reste à faire** et **quoi dire à la démo**. Il ne contient ni clé ni mot de passe.

## 1. Ce que tu reçois

| Élément | Où | Remarque |
|---|---|---|
| Le moteur, les scripts, les tests, le benchmark | Branche **`feat/hybrid`** sur GitHub (commit `c014b4c`) | Elle contient déjà ta branche `feat/eval`, fusionnée. Rien n'est sur `main`, aucune PR n'est ouverte. |
| **Snapshot de la collection `guides_bge`** | `guides_bge.snapshot` (55 Mo), envoyé par Drive ou WeTransfer | Pas dans Git. Sans lui, `RagEngine()` plante chez toi (la collection n'existe que dans le Qdrant de Yasmine). |
| **Passages trouvés pour tes 5 questions** | `retrieval_contexts.json`, envoyé par message | Les 5 passages de chaque question, dans les 3 modes. Permet d'évaluer avec Ragas **sans Qdrant**. |
| Résultats du benchmark | `docs/benchmark_s3.md` (dans la branche) | Recall@5 sur 10 requêtes, 3 modes |

**Ce que tu ne reçois pas, volontairement :** son `.env`. Chacun garde le sien.

## 2. Où en est le dépôt

| Branche | Contenu | État |
|---|---|---|
| `main` | Séances 1 et 2 | À jour jusqu'à la séance 2 |
| `feat/eval` | Ton travail (golden dataset, Ragas, fiche) | Poussée. Sa dernière version de `eval_ragas.py` (option `retrieve`) n'est **pas** poussée : pousse-la. |
| `feat/hybrid` | Moteur hybride + reranker + tests + benchmark, plus ta branche fusionnée | Poussée, **pas de PR** |

Règles : aucun commit direct sur `main`, aucune clé dans Git, et n'ajoute pas de ligne `Co-Authored-By` dans les commits. Ouvre les PR **une après l'autre** pour éviter un conflit sur `requirements.txt` : d'abord `feat/hybrid`, puis `feat/eval`. Lien pour la première : https://github.com/yasminemizouri1/SurvivalOps-Tunisia/pull/new/feat/hybrid

Ne réécris pas l'historique de `main` (un ancien commit, `c85b3f7`, contient une ligne `Co-Authored-By`) : c'est une décision qui revient à Yasmine.

## 3. Le faire tourner chez toi

```powershell
git fetch origin
git switch feat/hybrid
pip install -r requirements.txt
docker compose up -d
```

Restaurer le snapshot dans ton Qdrant (même version que `docker-compose.yml`). Dashboard : http://localhost:6333/dashboard, Collections, « Upload snapshot », nom `guides_bge`. Si le bouton n'existe pas :

```powershell
curl.exe -X POST "http://localhost:6333/collections/guides_bge/snapshots/upload?priority=snapshot" -F "snapshot=@guides_bge.snapshot"
```

Vérifier : la collection doit avoir **3 556 points**.

```powershell
python -c "from qdrant_client import QdrantClient; c = QdrantClient(url='http://localhost:6333', check_compatibility=False); print([(x.name, c.count(x.name).count) for x in c.get_collections().collections])"
```

Tester le moteur (compare vecteurs seuls, hybride, reranker ; premier lancement environ 1 minute) :

```powershell
python scripts\demo_hybrid.py
```

## 4. Utiliser le moteur dans ton script Ragas

```python
from app.services.rag_engine import RagEngine

engine = RagEngine(embed_model="BAAI/bge-m3")   # UNE seule fois
passages = engine.retrieve(question, k=5)        # mode="rerank" par défaut
contexts = [p["text"] for p in passages]         # dict : text, doc_id, page, category, score
engine.last_timings                              # ms par étape
```

Modes : `"dense"` (vecteurs seuls), `"hybrid"`, `"rerank"`.

Pièges :
- **Garde `embed_model="BAAI/bge-m3"`.** Ton `.env` contient `EMBED_MODEL=gemini-embedding-001`, et le moteur lit la même variable : sans l'argument, `load_dotenv()` le ferait planter. Les vecteurs de la collection sont des bge-m3 (1 024 dimensions, Cosine).
- **Mémoire** : bge-m3, le reranker et le traducteur sont chargés ensemble. Ferme le navigateur, sinon Windows peut afficher « paging file too small ».
- **Quota Gemini** : 20 requêtes par jour et par modèle. Commence par `rerank` sur 3 questions.
- **Traduction** : BM25 reçoit la question traduite en anglais par un modèle local (`opus-mt`, pas de quota, environ 500 ms).

## 5. Les chiffres mesurés

**Recall@5 sur les 10 requêtes de `docs/benchmark_queries.md`** (CPU portable, sans GPU) :

| Mode | Recall@5 (doc + page) | Recall@5 (doc seul) | MRR@5 | Temps moyen |
|---|---|---|---|---|
| Vecteurs seuls | 0,70 (7/10) | 0,90 | 0,53 | 290 ms |
| Hybride (vecteurs + BM25 + RRF) | **0,90 (9/10)** | 1,00 | **0,63** | 904 ms |
| Hybride + reranker | 0,90 (9/10) | 1,00 | 0,54 | 5 646 ms |

(Le MRR a été calculé à la main à partir du tableau détaillé.)

**Latence d'une requête :** vecteurs 260 à 370 ms, traduction environ 500 ms, BM25 + RRF environ 20 ms, reranker 3,3 à 3,9 s pour 10 candidats. **Les cibles (retrieval < 200 ms, reranker < 150 ms) ne sont pas atteintes** : `bge-reranker-base` coûte environ 330 ms par paire sur ce CPU. Le reranker traite **10 candidats, pas 20** (20 prenaient 6,6 s). À écrire tel quel dans ta fiche.

**Sur tes 5 questions** (`retrieval_contexts.json`) : la page prévue est dans le Top-5 pour 3 questions en vecteurs seuls, 4 en hybride, 4 avec reranker. La **question 4** (eau minimale par personne) n'est trouvée dans aucun mode : le bon document est trouvé, pas la bonne page. Le LLM n'aura peut-être pas la phrase « 15 litres par personne et par jour » : à noter dans la fiche.

**Ce que l'on peut dire honnêtement :**
- Le gain de Recall vient de l'**hybride** (BM25 sur la question traduite rattrape Q2, les gouttes de Javel).
- Le **reranker ne gagne pas de Recall** : 2 questions améliorées (Q5, Q7), 4 avec un rang moins bon (Q2, Q8, Q9, Q10). Pour Q2 et Q10, il remonte d'autres passages aussi valables : le benchmark n'accepte qu'une page par question, donc il est sévère pour lui. Seule Q8 (équipes médicales) est une vraie dégradation (il place un passage sur la dialyse en tête). Ces jugements viennent des débuts de passages, pas d'une lecture complète.

## 6. Ce qu'il reste à faire

| # | Tâche | Qui | Quand |
|---|---|---|---|
| 1 | Restaurer le snapshot, lancer `demo_hybrid.py` | Toi | Tout de suite |
| 2 | Brancher les passages (`retrieval_contexts.json` ou `RagEngine`) dans `eval_ragas.py`, lancer Ragas (3 questions d'abord, `rerank` puis `dense` pour comparer avant/après) | Toi | Aujourd'hui |
| 3 | Pousser ta dernière version de `eval_ragas.py` sur `feat/eval` | Toi | Aujourd'hui |
| 4 | Compléter la latence de `docs/fiche_evaluation_ia.md` avec les chiffres ci-dessus | Toi | Aujourd'hui |
| 5 | 10 triplets de plus (15 en tout) dans `data/benchmark_golden.json`, vérifiés dans les PDF | Toi | Avant la séance 4 |
| 6 | PR `feat/hybrid` vers `main`, puis PR `feat/eval` | Toi | Avant la séance 4 |
| 7 | Livrable « propre et testé » : `retrieve()` n'est pas testé (seulement RRF et BM25, 6 tests : `python -m unittest discover -s tests -t . -v`) | Toi (optionnel) | Avant la séance 4 |

La fiche d'évaluation doit aussi dire : la Faithfulness de 1,000 vient d'une seconde exécution de la question 4 (premier essai 0,800, sous l'objectif de 0,85) ; le même modèle écrit et juge ; 5 questions, c'est peu.

## 7. La démo (4 minutes) et la partie de Yasmine

| Minute | Contenu | Qui |
|---|---|---|
| 1 | Logique dense + BM25 + RRF | Yasmine (ou toi si elle est absente) |
| 2 | Live : candidats avant et après reranker | Yasmine (ou toi) |
| 3 | Scores Ragas et latence mesurée | Toi |
| 4 | Questions : scalabilité, hallucinations, tokens | Vous deux |

**Avant d'entrer :** ferme le navigateur, Docker lancé, lance `python scripts\demo_hybrid.py` une fois et garde la sortie à l'écran (le chargement prend environ une minute : ne le fais pas devant le jury). Adapte les phrases à ce qui s'affiche réellement.

**Minute 1, l'essentiel :** deux méthodes qui se complètent. Les vecteurs (bge-m3) comprennent le sens, même du français vers l'anglais. BM25 retrouve les mots exacts (chiffres, sigles, « 8 gouttes »). Les guides sont en anglais et BM25 ne traverse pas les langues : on traduit la question avec un petit modèle local. Chaque méthode donne ses 20 meilleurs ; **RRF** : chaque passage reçoit `1 / (60 + rang)` dans chaque liste, et on additionne. On utilise les **rangs**, pas les scores, car les deux échelles diffèrent ; 60 est la valeur classique, il évite qu'un seul premier rang écrase le reste. Résultat : 7 questions sur 10 avec les vecteurs seuls, 9 avec l'hybride.

**Minute 2, l'essentiel** (question « Comment rendre l'eau potable en situation d'urgence ? ») :
- *Vecteurs seuls* : en tête, un passage de `emergency-water-supply p.63` (« si un autre réseau public est disponible… »), proche mais peu direct. La fiche CDC « Make Water Safe » n'est qu'au rang 3.
- *Hybride* : la fiche CDC (`make-water-safe-during-emergency-p p.1`) passe en tête, mais BM25 fait entrer un passage sur les pannes de courant (`cdc_power_outage_fact_sheet p.1`).
- *Reranker* : il lit la question et chaque passage ensemble et note de 0 à 1. La fiche CDC garde la tête (0,999), un passage de `cdc_stacks p.25` sur la désinfection à l'eau de Javel entre, et le passage sur les pannes de courant disparaît. Prix : environ 3,5 s pour 10 candidats, contre une cible de 150 ms.

## 8. Questions probables

| Question | Réponse |
|---|---|
| Pourquoi deux étapes (candidats puis Top-5) ? | Le reranker est précis mais coûteux : il lit chaque couple question + passage. On ne l'applique qu'à peu de candidats. |
| Pourquoi RRF plutôt qu'additionner les scores ? | Les scores vectoriels et BM25 n'ont pas la même échelle ; les rangs, si. |
| Pourquoi traduire ? | « Eau » ne trouve pas « water » dans BM25. Sans traduction, Q2 (gouttes de Javel) n'était pas dans le Top-5 ; avec, elle est au rang 3. |
| Le reranker améliore-t-il ? | Pas le Recall sur nos 10 questions (0,90 comme l'hybride), et il en dégrade une (Q8). Notre benchmark n'accepte qu'une page par question alors que plusieurs passages peuvent répondre (Q2, Q10) : il est donc sévère pour lui. |
| Pourquoi la latence est loin de la cible ? | Processeur portable sans GPU. Sur GPU ou avec un modèle plus léger ou quantifié, cela pourrait passer sous la cible, **mais ce n'est pas mesuré**. |
| Scalabilité ? | BM25 est construit en mémoire au démarrage (3 556 passages) : suffisant ici. Avec des millions de passages, il faudrait un index dédié (par exemple des vecteurs sparse dans Qdrant). C'est une piste, pas un test. |
| Hallucinations ? | La recherche ne génère rien. La Faithfulness de la réponse est mesurée avec Ragas ; la question 4 montre que le juge peut être instable. |
| Budget de tokens ? | 5 passages d'environ 900 caractères : de l'ordre de 1 000 à 1 500 tokens de contexte (estimation, pas une mesure). |

## 9. Ce que tu peux décider seul

- Le nombre de candidats du reranker (`rerank_candidates`, 10 par défaut) : plus c'est grand, plus c'est lent.
- Quels modes évaluer avec Ragas, selon ton quota.
- L'ordre et le texte des PR.

À ne pas faire sans Yasmine : réécrire l'historique de `main`, ou changer le contrat (collection `guides_bge`, modèle `BAAI/bge-m3`, dimension 1 024, Cosine).
