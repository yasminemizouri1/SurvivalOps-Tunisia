# Brief pour Ayoub — SurvivalOps Tunisia

Bienvenue dans le projet. Ce document te dit **ce qu'est le projet, ce qui est déjà fait, et ce que tu dois faire en séance 2**, étape par étape. Lis-le en entier avant de commencer (15 min).

Dépôt : https://github.com/yasminemizouri1/SurvivalOps-Tunisia

---

## 1. Le projet en 2 minutes

**SurvivalOps Tunisia** est un assistant de décision pour la gestion de crise. Le scénario est fictif (apocalypse zombie sur une carte de la Tunisie), mais les données et méthodes sont réelles (guides CDC, Ready.gov, OMS, FEMA).

**Le problème :** en crise, un opérateur doit croiser des guides de procédures, des stocks chiffrés, des abris/routes et une carte. Une recherche par mots-clés ou un simple LLM ne sait pas répondre à : « 150 survivants, 8 jours de nourriture, épidémie près de l'abri Alpha : que faire ? ». Il faut du **calcul**, du **graphe** et des **procédures**.

**La solution :** l'opérateur pose sa question en français. Un **routeur** choisit l'outil, puis la réponse arrive en streaming **avec ses sources citées** :

| Outil | Rôle | Base |
|---|---|---|
| RAG hybride | Retrouver une procédure dans les guides | Qdrant |
| SQL | Calculer eau/nourriture (aucun chiffre ne vient du LLM) | PostgreSQL |
| Graphe | Trouver un chemin sûr entre abris | Neo4j |

Architecture détaillée : [architecture.md](architecture.md). Backlog complet : [matrice_moscow_backlog.md](matrice_moscow_backlog.md). Jalon final : **séance 7 (soutenance, 40 % de la note)**.

## 2. Qui fait quoi

| | Yasmine (A) | Ayoub (B) |
|---|---|---|
| Rôle | IA / RAG | Data / Fullstack |
| Responsabilités | Ingestion, Qdrant, recherche hybride, reranker, routeur, évaluation Ragas | PostgreSQL, Neo4j, simulation, API, frontend/carte, CI/CD, Docker |

Règle : **chaque Pull Request est relue par l'autre**.

## 3. Ce qui est déjà fait

- Cadrage, backlog MoSCoW, pitch S1, architecture (dans `docs/`).
- Dépôt GitHub structuré : `backend/`, `ingestion/`, `frontend/`, `data/`, `docs/`.
- `docker-compose.yml` : Qdrant + PostgreSQL/PostGIS + Neo4j, **testé, les 3 services démarrent**. Volumes nommés et secrets dans `.env`.
- Données brutes dans `data/raw/` (voir `data/raw/SOURCES.md`) :
  - 14 guides PDF (`guides/`), il en manque **1** pour atteindre l'exigence M1 (≥ 15) ;
  - `fema/disaster_declarations.csv` (10 000 déclarations) ;
  - `geo/tunisia_adm1.geojson` (24 gouvernorats).
- Le dossier `backend/` et le code applicatif sont **vides** pour l'instant (fichiers `.gitkeep`).

## 4. Démarrer sur ta machine

```bash
git clone https://github.com/yasminemizouri1/SurvivalOps-Tunisia.git
cd SurvivalOps-Tunisia
cp .env.example .env      # puis remplis les valeurs (mot de passe de ton choix)
docker compose up -d
docker compose ps         # les 3 services doivent être « Up »
```

Vérifications : Qdrant http://localhost:6333/dashboard · Neo4j http://localhost:7474 (utilise `NEO4J_USER` / `NEO4J_PASSWORD` de ton `.env`).

**Ne commit jamais `.env`** (il est ignoré par Git, vérifie avec `git status`). Docker Desktop a besoin de plusieurs Go libres sur le disque système.

## 5. La séance 2 : ce qu'on doit livrer

Thème : **ingestion, chunking et base vectorielle**. Démo live de 4 minutes, notée sur 20 (5 % de la note finale).

Le pipeline à construire : `PDF → texte propre → chunks → vecteurs → Qdrant → recherche filtrée`.

Barème : stratégie de chunking /5 · infrastructure Docker /5 · démo de retrieval /6 · richesse des métadonnées /2 · maîtrise technique /2.

## 6. Tes tâches, en détail

Yasmine écrit le cœur RAG (`ingest.py`, collection Qdrant, `search_test.py`). **Toi, tu prépares l'infrastructure, le corpus et les tests.**

### Tâche 1 — Finaliser Docker Compose (≈ 15 min) · pèse sur 5 pts

**Pourquoi :** le jury note « services démarrés proprement, volumes persistants, variables sécurisées, réseaux isolés ».

**À faire :**
1. Vérifier que `docker-compose.yml` démarre sans erreur sur ta machine.
2. **Ajouter un réseau isolé** (il manque). Exemple : déclarer `networks: survivalops:` et l'ajouter à chaque service.
3. Vérifier que les mots de passe viennent tous de `.env` (aucun mot de passe écrit en clair dans le YAML).
4. Vérifier que `.env.example` contient toutes les variables nécessaires.

**Résultat attendu :** `docker compose up -d` puis `docker compose ps` affiche 3 services « Up », et `docker network ls` montre le réseau du projet.

### Tâche 2 — Préparer le corpus (≈ 20 min)

**Pourquoi :** Yasmine ne peut pas ingérer un document illisible, et le backlog (M1) exige **≥ 15 documents**.

**À faire :**
1. Ouvrir **chacun des 14 PDF** de `data/raw/guides/` et vérifier qu'il s'ouvre et contient du texte (pas une image scannée).
2. Attention au fichier `make-water-safe-during-emergency-p.pdf` : vérifier qu'il s'agit d'un vrai PDF (il peut être mal téléchargé).
3. Trouver et télécharger un **15ᵉ guide** officiel (par exemple un autre guide CDC, OMS ou Ready.gov sur l'eau, la nourriture ou les épidémies). L'ajouter à `data/raw/guides/` **et** à `data/raw/SOURCES.md` (nom, pages, URL).
4. Créer un tableau `docs/corpus.md` qui liste pour chaque document : `doc_id`, source (organisme), `category`, année, nombre de pages.

**Catégories à utiliser** (à valider avec Yasmine, ce sont les valeurs du filtre de la démo) : `ready_gov`, `cdc`, `oms`, `sphere`.

**Résultat attendu :** `docs/corpus.md` complet avec ≥ 15 lignes.

### Tâche 3 — Écrire les 10 requêtes de test (≈ 15 min) · sert au benchmark

**Pourquoi :** le livrable de la séance 3 demande de mesurer **Recall@5 sur 10 requêtes** avec deux découpages différents. Il faut une vérité de référence.

**À faire :** créer `docs/benchmark_queries.md` (ou un fichier JSON) avec 10 questions. Pour chacune :
- la question (en français ou en anglais) ;
- le **document** et la **page** où se trouve la réponse (tu les trouves en ouvrant le PDF) ;
- la catégorie.

Exemples : « Comment rendre l'eau potable en urgence ? » (CDC), « Quelle quantité d'eau par personne et par jour ? » (Sphere), « Que mettre dans un kit d'urgence ? » (Ready.gov).

**Conseil :** varie les documents et les types de questions (procédure, quantité, définition).

### Tâche 4 — Schéma PostgreSQL de base (≈ 15 min)

**Pourquoi :** le calcul des besoins (M3) lira l'inventaire dans PostgreSQL. Autant préparer les tables dès maintenant.

**À faire :** créer `backend/sql/init.sql` avec au minimum :
- `resources` (type : eau, nourriture… ; quantité ; unité) ;
- `shelters` (nom, gouvernorat, capacité, niveau de risque, **marqué fictif**) ;
- `events` (type, date, gouvernorat, **fictif**).

Mentionner en commentaire le calcul de référence du backlog : 150 survivants × 30 jours → eau ≈ 17 033 L.

**Résultat attendu :** le fichier existe et s'exécute sans erreur dans PostgreSQL (`docker compose exec postgres psql ...`).

### Tâche 5 — Préparer la démo (≈ 10 min)

**Pourquoi :** la démo dure 4 minutes, il n'y a pas de temps pour tâtonner.

**À faire :**
- Fenêtres prêtes : `docker compose ps`, dashboard Qdrant, terminal.
- Préparer ta partie (minute 2) : montrer les conteneurs actifs et le dashboard de la base vectorielle.

### Tâche 6 — Dépendances pour la séance 3 (avant la prochaine séance)

Installer et ajouter au fichier de dépendances Python : `ragas`, `datasets`. Vérifier que `import ragas` fonctionne.

## 7. Ce qu'on doit décider ensemble avant de coder (5 min)

C'est le « contrat » entre vos deux parties :

- **Nom de la collection Qdrant** : `guides` (proposition).
- **Champs du payload** : `doc_id`, `source`, `page`, `category`, `date`, `chunk_id`, `parent_id`.
- **Catégories** : `ready_gov`, `cdc`, `oms`, `sphere`.
- **Emplacement des scripts** : la grille de notation demande `python scripts/search_test.py`. On recrée donc un dossier `scripts/` avec `ingest.py` et `search_test.py`.

## 8. Travailler avec Git

Chacun sur sa branche, jamais directement sur `main` :

```bash
git checkout -b feat/infra            # toi (Yasmine : feat/ingestion)
# ... tes modifications ...
git add <fichiers précis>             # évite « git add . », vérifie avec git status
git commit -m "feat: ajoute le réseau isolé dans docker-compose"
git push -u origin feat/infra
```

Puis ouvre une **Pull Request** sur GitHub ; Yasmine la relit avant le merge. Messages de commit : `feat:`, `fix:`, `docs:`, `test:`, `chore:`.

## 9. La démo de 4 minutes

| Minute | Contenu | Qui |
|---|---|---|
| 1 | Corpus et choix du chunking | Yasmine |
| 2 | Docker actifs et dashboard Qdrant | **Ayoub** |
| 3 | `python scripts/search_test.py` en direct, avec filtre | Yasmine |
| 4 | Questions (HNSW, distance, mémoire) | Les deux |

## 10. Vocabulaire à connaître pour les questions du jury

- **Embedding** : texte transformé en liste de nombres (1024 avec `bge-m3`) qui représente son sens.
- **Chunk** : un morceau de document ; **parent-document** : on cherche sur de petits chunks, on répond avec le grand morceau autour.
- **Base vectorielle (Qdrant)** : stocke les vecteurs et retrouve les plus proches.
- **Cosine** : mesure de proximité par l'angle entre deux vecteurs.
- **HNSW** : index en graphe qui évite de comparer tous les vecteurs.
- **Top-k** : les k meilleurs résultats. **Recall@5** : part des questions où le bon passage est dans le Top-5.
- **Payload / métadonnées** : source, page, catégorie attachées à chaque chunk, pour citer et filtrer.
- **Volume Docker** : garde les données quand le conteneur s'arrête.
- **Coût mémoire** : 1 vecteur de 1024 nombres ≈ 4 Ko ; 10 000 chunks ≈ 40 Mo, plus le graphe HNSW.

## 11. Checklist de fin de séance

- [ ] `docker compose up -d` fonctionne, réseau isolé ajouté
- [ ] 15 documents dans `data/raw/guides/`, `SOURCES.md` à jour
- [ ] `docs/corpus.md` rempli
- [ ] 10 requêtes de test avec réponses attendues
- [ ] `backend/sql/init.sql` créé et testé
- [ ] `ragas` et `datasets` installés
- [ ] Tout poussé sur ta branche, Pull Request ouverte

## 12. En cas de blocage

- Docker ne démarre pas : vérifie l'espace libre du disque système, puis `wsl --shutdown` et relance Docker Desktop.
- Port déjà utilisé : arrête l'autre service ou change le port dans `docker-compose.yml`.
- Une question sur le projet : relis [architecture.md](architecture.md), sinon demande à Yasmine.
