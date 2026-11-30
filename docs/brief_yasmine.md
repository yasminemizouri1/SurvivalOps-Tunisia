# Brief Yasmine — Séance 2 : pipeline RAG

Rôle : **A, IA / RAG**. Tu construis `PDF → texte → chunks → vecteurs → Qdrant → recherche filtrée`. C'est la partie la plus lourde du barème : chunking /5, retrieval /6, payload /2.

Pour la partie d'Ayoub (infra, corpus, requêtes de test), voir [brief_ayoub.md](brief_ayoub.md).

---

## Étape 0 — Le contrat avec Ayoub (5 min)

À fixer ensemble avant de coder :

| Élément | Valeur proposée |
|---|---|
| Collection Qdrant | `guides` |
| Champs du payload | `doc_id`, `source`, `page`, `category`, `date`, `chunk_id`, `parent_id` |
| Catégories | `ready_gov`, `cdc`, `oms`, `sphere` |
| Scripts | `scripts/ingest.py`, `scripts/search_test.py` (la grille demande `python scripts/search_test.py`) |

## Étape 1 — Environnement Python (10 min)

```bash
python -m venv .venv
.venv\Scripts\activate
pip install pymupdf qdrant-client sentence-transformers tqdm
```

- **Disque :** le modèle `BAAI/bge-m3` pèse environ 2,3 Go et va dans le cache de ton profil (C:). Avant de lancer, mets le cache sur D: : `set HF_HOME=D:\hf_cache`.
- **Vitesse :** `bge-m3` sur CPU est lent. Pour tester, utilise d'abord un petit modèle multilingue (`intfloat/multilingual-e5-small`, dimension 384), puis `bge-m3` pour l'ingestion finale. Si tu changes de modèle, la dimension de la collection change aussi.

## Étape 2 — Lire et nettoyer (`ingest.py`, partie 1)

**Pourquoi :** un texte sale donne de mauvais vecteurs.

- Parcourir `data/raw/guides/*.pdf` avec PyMuPDF, page par page, dans un `try/except` : un PDF cassé ne doit pas arrêter le script.
- Normaliser : espaces insécables, césures de fin de ligne, encodage UTF-8.
- **Tableaux :** `page.find_tables()` de PyMuPDF, convertis en markdown, gardés comme chunks à part.
- Conserver le **numéro de page** avec chaque texte.

## Étape 3 — Chunking parent-document (partie 2)

**Pourquoi :** le critère vaut 5 points et le barème punit les coupures aberrantes.

- **Parent :** une section ou un groupe de pages, environ 3 000 à 4 000 caractères.
- **Enfant :** environ 800 à 1 000 caractères, découpé sur les paragraphes et les phrases (jamais au milieu d'une phrase), avec un léger chevauchement.
- Chaque enfant garde un `parent_id`. Le plus simple : stocker `parent_text` dans le payload de l'enfant.
- Justification à dire en minute 1 : « petit pour chercher avec précision, grand pour donner du contexte au LLM ».

## Étape 4 — Métadonnées (partie 3)

Chaque chunk reçoit son payload complet : `doc_id`, `source` (URL), `page`, `category`, `date`, `chunk_id` (UUID), `parent_id`. La catégorie et la date viennent de `docs/corpus.md` (fait par Ayoub) ; en attendant, un dictionnaire dans le script suffit.

## Étape 5 — Embeddings (partie 4)

```python
from sentence_transformers import SentenceTransformer
model = SentenceTransformer("BAAI/bge-m3")
vectors = model.encode(textes, batch_size=32, normalize_embeddings=True)
```

Utilise le **même** modèle pour la question à la recherche.

## Étape 6 — Collection Qdrant (HNSW + Cosine)

```python
from qdrant_client import QdrantClient, models

client = QdrantClient(url="http://localhost:6333")
client.create_collection(
    collection_name="guides",
    vectors_config=models.VectorParams(size=1024, distance=models.Distance.COSINE),
    hnsw_config=models.HnswConfigDiff(m=16, ef_construct=100),
)
client.create_payload_index("guides", "category", models.PayloadSchemaType.KEYWORD)
```

L'index sur `category` rend le filtre rapide pendant la recherche HNSW. Retiens `m=16` et `ef_construct=100` pour le jury : plus ils sont grands, meilleur est le recall, mais plus la mémoire et le temps d'indexation augmentent.

## Étape 7 — Insertion par lots

- Lots de **64** avec `client.upsert(...)`, un UUID par point.
- Barre de progression (`tqdm`) : le jury doit voir la progression.
- À la fin, vérifier le nombre de points dans le dashboard : http://localhost:6333/dashboard

## Étape 8 — `scripts/search_test.py`

1. Encoder la question avec le même modèle.
2. `client.query_points("guides", query=vecteur, limit=5, query_filter=...)` avec un filtre sur `category`.
3. Afficher pour chaque résultat : **score**, document, page, début du texte.

Prépare **deux requêtes** pour la démo : une sans filtre, une avec filtre (`category = "oms"`) pour montrer la différence.

## Étape 9 — Benchmark Recall@5 (livrable séance 3)

- Reprendre les 10 requêtes d'Ayoub (`docs/benchmark_queries.md`).
- Ingérer avec **deux tailles de chunk** (par exemple 400 et 1 000 caractères) dans deux collections.
- Pour chaque requête : le bon document et la bonne page sont-ils dans le Top-5 ? Recall@5 = succès ÷ 10.
- Noter les deux résultats dans un tableau : c'est le rapport de benchmark demandé.

## Étape 10 — Ta partie de la démo (4 min)

| Minute | Contenu | Qui |
|---|---|---|
| 1 | Corpus, taille des chunks, pourquoi le parent-document | **Yasmine** |
| 2 | Docker actifs et dashboard Qdrant | Ayoub |
| 3 | `python scripts/search_test.py` en direct, avec filtre | **Yasmine** |
| 4 | Questions HNSW, Cosine, mémoire | Les deux |

Réponses prêtes pour la minute 4 :
- **Pourquoi Cosine ?** Il compare la direction (le sens), pas la longueur du vecteur.
- **Pourquoi HNSW ?** Il évite de comparer tous les vecteurs ; recherche très rapide avec une petite perte de précision réglable.
- **Coût mémoire ?** 1 vecteur de 1024 nombres × 4 octets ≈ 4 Ko ; 10 000 chunks ≈ 40 Mo, plus le graphe HNSW.

## Ordre conseillé

| Quand | Quoi |
|---|---|
| 0–15 min | Contrat, environnement, un PDF lu et nettoyé |
| 15–35 min | Chunking, métadonnées, embeddings sur 2 ou 3 documents |
| 35–50 min | Collection, insertion par lots, ingestion complète |
| 50–60 min | `search_test.py` et répétition de la démo |
| Avant la séance 3 | Benchmark à deux découpages |

**Conseil :** fais marcher le pipeline sur **un seul PDF** de bout en bout avant de lancer les 14. C'est le moyen le plus rapide de repérer les bugs.

## Checklist de fin de séance

- [ ] Environnement Python et modèle d'embeddings fonctionnels
- [ ] `scripts/ingest.py` : lecture, nettoyage, chunking parent-document, payload complet
- [ ] Collection `guides` créée (Cosine, HNSW, index sur `category`)
- [ ] Ingestion complète par lots de 64, nombre de points vérifié dans le dashboard
- [ ] `scripts/search_test.py` : Top-5 avec filtre, scores affichés
- [ ] Démo répétée (minutes 1 et 3)
- [ ] Benchmark à deux découpages lancé
- [ ] Pull Request relue par Ayoub (aucun commit direct sur `main`)
