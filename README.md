# SurvivalOps Tunisia

[![CI](https://github.com/yasminemizouri1/SurvivalOps-Tunisia/actions/workflows/ci.yml/badge.svg)](https://github.com/yasminemizouri1/SurvivalOps-Tunisia/actions/workflows/ci.yml)

Assistant décisionnel de gestion de crise pour opérateurs de protection civile, illustré par un scénario fictif d'apocalypse zombie sur une carte de la Tunisie.

> Projet Fédérateur IA & Big Data (M2) — scénario fictif, connaissances et méthodes réelles. Simulation pédagogique : ne remplace pas les services d'urgence.

## Ce que fait l'application

L'opérateur pose une question en français. Un routeur à règles choisit **un** outil :

1. **documents** : recherche hybride dans 16 guides d'urgence, puis réponse en streaming avec citations ;
2. **calcul** : stocks et besoins calculés en SQL, sans LLM ;
3. **itinéraire** : plus court chemin dans un graphe Neo4j qui évite les zones infectées, sans LLM.

L'interface ajoute une carte (Grand Tunis, position de l'utilisateur, itinéraire vers chaque abri) et une
page pour gérer les stocks et les survivants. **Abris, hôpitaux, routes, stocks et zones infectées sont
fictifs.** Par défaut les réponses documentaires sont factices (`LLM_MODE=mock`) ; `LLM_MODE=gemini`
active le LLM.

### État d'avancement

| Réalisé | Prévu au cadrage, non réalisé |
|---|---|
| Recherche dense + BM25 + RRF, reranker | RAG multimodal (tableaux, images) |
| Routeur à règles, calculs SQL, graphe Neo4j | Planification combinant plusieurs outils, Text-to-SQL |
| API FastAPI (SSE), interface React, carte | PostGIS, générateur d'événements simulés |
| Tests, CI, Docker ; manifestes Kubernetes (non déployés) | Traçage Langfuse, garde-fous (PII, seuil de refus), cache |

Limites des mesures : Recall@5 sur 10 questions (sans BM25 seul), Ragas sur 5 des 15 questions de
référence, premier token en plusieurs secondes sur CPU (objectif : moins de 800 ms).

## Architecture

```mermaid
flowchart TD
    U[Utilisateur] --> UI[React : chat, carte, ressources]
    UI --> API[FastAPI async]
    API --> R{Routeur à règles}
    R --> H[Recherche hybride<br/>dense + BM25 + RRF]
    R --> S[Calculs SQL]
    R --> G[Itinéraire sûr]
    H --> Q[(Qdrant)]
    H --> L[LLM : réponse citée]
    S --> P[(PostgreSQL)]
    G --> N[(Neo4j)]
```

## Structure du dépôt

```
.github/workflows/   CI (ruff + pytest)
backend/
  api/               FastAPI async, streaming SSE
  agents/            routeur et outils (SQL, graphe, itinéraires)
  tests/             pytest
scripts/             ingestion du corpus, benchmarks, évaluation
frontend/            React + Leaflet
data/
  raw/               corpus brut (guides PDF, FEMA, GeoJSON)
  processed/         données nettoyées (ignorées par Git)
docs/                cadrage, backlog, architecture, choix techniques, évaluation
docker-compose.yml   Qdrant + PostgreSQL/PostGIS + Neo4j
.env.example         variables d'environnement (jamais de secret réel)
```

## Démarrage rapide

```bash
cp .env.example .env        # puis remplir les valeurs (ne jamais committer .env)
docker compose up -d        # Qdrant, PostgreSQL, Neo4j
```

Qdrant : http://localhost:6333/dashboard · Neo4j : http://localhost:7474

## Backlog MoSCoW

Jalon final : **séance 7 (soutenance)**. MVP gelé à la fin de la semaine 1. Détail complet et critères d'acceptation : [docs/matrice_moscow_backlog.md](docs/matrice_moscow_backlog.md). Ci-dessous, le **plan initial** ; l'avancement réel est en haut de cette page.

### Must Have (indispensables)

| ID | User Story | Critère d'acceptation clé | Qui | Sem. |
|---|---|---|---|---|
| M1 | Ingestion et chunking des guides | ≥ 15 docs, parent-document, métadonnées `source/type/page`, `make ingest` | A | 2 |
| M2 | Recherche hybride + reranker | Qdrant dense + BM25, RRF, Cross-Encoder, Recall@5 ≥ 0,80 | A | 3 |
| M3 | Besoins calculés depuis l'inventaire | PostgreSQL ; 150 survivants / 30 jours → eau ≈ 17 033 L, 100 % de justesse | B | 3 |
| M4 | Graphe d'abris, routes et menaces | Neo4j ≥ 10 abris/hôpitaux, ≥ 20 routes pondérées, chemin évitant une zone infectée | B | 3–4 |
| M5 | Routeur RAG / SQL / Graphe | Précision ≥ 90 % sur 50 questions, décision journalisée | A | 4–5 |
| M6 | Réponse citée en streaming | FastAPI async, SSE, 1er token < 800 ms, citations des chunks | A | 3–5 |
| M7 | Tableau de bord | React + Leaflet (24 gouvernorats, zoom Grand Tunis), chat avec citations, « fictif » | B | 4–6 |
| M8 | CI/CD | GitHub Actions : ruff + pytest, `main` protégée, Conventional Commits | B | 2 |
| M9 | Environnement reproductible | `docker compose up` : Qdrant + PostgreSQL + Neo4j | B | 1–2 |
| M10 | Évaluation du RAG | BM25 / dense / hybride / hybride + reranker sur ≥ 50 questions | A | 6 |
| M11 | Outil géospatial `find_safe_route` | Interface stable, version MVP sur Neo4j, appelée par le routeur | B | 4 |

### Should Have

| ID | User Story | Critère d'acceptation clé |
|---|---|---|
| S1 | Évaluation continue Ragas (Langfuse) | Faithfulness ≥ 0,85, scores sauvegardés |
| S2 | Cache sémantique Redis | Latence réduite d'au moins 50 % sur requêtes en cache |
| S3 | Garde-fous : PII et refus si preuve insuffisante | « Information non disponible » si score < seuil, 10 cas pièges |
| S4 | Générateur d'événements d'épidémie simulés | ≥ 500 événements reproductibles (seed fixe) |

### Could Have

| ID | User Story |
|---|---|
| C1 | Mode jeu : bouton « Jour suivant » (consommation, propagation) |
| C2 | Plan de survie multi-étapes (RAG + SQL + graphe dans une réponse) |
| C3 | Prédiction de rupture de stock |
| C4 | Manifestes Kubernetes |
| C5 | Requêtes PostGIS derrière l'interface géospatiale de M11 |
| C6 | Tranche multimodale : tableaux et quelques images/cartes |

Ordre de coupe en cas de retard : C1, C6, C5, puis C3.

### Won't Have (exclus du MVP)

- Fine-tuning d'un LLM.
- Import complet d'OpenStreetMap et routage routier réel (pgRouting).
- Plusieurs LLM et frameworks d'orchestration supplémentaires.
- Agent autonome de planification (le routeur reste contrôlé).
- Profils de survivants complets, authentification multi-utilisateurs, facturation.
- Moteur de jeu 3D.

## Équipe et responsabilités

| Membre | Rôle principal | Responsabilités |
|---|---|---|
| Yasmine Mizouri | IA / RAG | Ingestion, Qdrant, retrieval hybride, reranker, routeur, évaluation Ragas |
| Ayoub Louati | Data / Fullstack | PostgreSQL, Neo4j, simulation, API, frontend/carte, CI/CD, Docker |

Revue croisée obligatoire : chaque Pull Request est relue par l'autre membre.

## Conventions Git

- Branches : `main` (stable), `dev`, `feat/<sujet>`, `fix/<sujet>`.
- Commits : Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `chore:`).
- Aucun secret dans Git ; seul `.env.example` est versionné.

## Documents du projet

- [Fiche de cadrage](docs/fiche_cadrage_projet.md) (plan initial, séance 1)
- [Backlog MoSCoW](docs/matrice_moscow_backlog.md)
- [Architecture détaillée](docs/architecture.md)
- [Choix de la base vectorielle](docs/choix_base_vectorielle.md)

## API (séance 4)

```powershell
pip install -r requirements.txt
docker compose up -d qdrant postgres
uvicorn backend.api.main:app --port 8000
```

Documentation interactive : http://localhost:8000/docs

| Endpoint | Rôle |
|---|---|
| `POST /api/v1/chat/stream` | Question (`prompt`, `session_id`, `top_k`, `mode`), réponse en SSE |
| `GET /api/v1/sessions/{id}/messages` | Historique et citations |
| `GET /health` | Qdrant, PostgreSQL et moteur ; 503 si l'un manque |

Format des événements (`data: {...}` suivi d'une ligne vide) :

| `type` | Champs |
|---|---|
| `status` | `message`, `session_id` (premier événement) |
| `sources` | `citations` (texte du chunk, score, `score_type`), envoyé avant les tokens |
| `token` | `content` |
| `done` | `session_id`, `sources`, `retrieval_ms`, `ttft_ms`, `latency_ms`, `total_latency_ms` |
| `error` | `message` |

Variables `.env` : `LLM_MODE` (`mock` par défaut, `gemini` pour le vrai LLM), `LLM_API_KEY`, `LLM_MODEL`, `RAG_MODE` (`hybrid` par défaut).

Exemple : `curl.exe -N -X POST http://localhost:8000/api/v1/chat/stream -H "Content-Type: application/json" --data-binary "@backend/examples/question.json"`

## Interface web (séance 5)

React + TypeScript (Vite), dans `frontend/`. L'API doit tourner sur le port 8000.

```bash
cd frontend
npm install
cp .env.local.example .env.local   # optionnel
npm run dev                        # http://localhost:5173
npm run build                      # vérification des types + build
```

| Élément | Fichier |
|---|---|
| Flux SSE, bouton Stop (`AbortController`), tampon de 50 ms | `src/hooks/useChatStream.ts` |
| Bulles, curseur, pastilles de citation | `src/components/MessageBubble.tsx` |
| Volet de la source (texte du passage et score) | `src/components/SourceDrawer.tsx` |
| TTFT, latence, pertinence moyenne | `src/components/AnalyticsBar.tsx` |

La jauge est la moyenne des scores Cross-Encoder des passages : ce n'est pas la probabilité que la réponse soit juste. En mode `hybrid` (score RRF), elle affiche « n/a ».

## Qualité et CI (séance 6)

```bash
pip install -r requirements-dev.txt
pytest -v
ruff check . && ruff format --check . && mypy
```

Le workflow `.github/workflows/ci.yml` lance ces contrôles et le build du frontend à chaque push et pull request. Résultats et couverture : [docs/rapport_tests.md](docs/rapport_tests.md).

## Production locale (séance 7)

Six conteneurs : `frontend` (nginx), `api`, `retriever` (modèles), `qdrant`, `postgres`, `neo4j`. Les trois premiers tournent sans root. Prévoir environ 8 Go de mémoire pour Docker.

La pile a ses propres volumes : au premier lancement, restaurer le snapshot Qdrant (PowerShell, depuis la racine) :

```powershell
$env:HF_CACHE_DIR="D:/hf_cache"   # optionnel : réutiliser un cache de modèles existant
docker compose -f docker-compose.prod.yml up -d --wait qdrant
curl.exe -X POST "http://127.0.0.1:6335/collections/guides_bge/snapshots/upload?priority=snapshot" -F "snapshot=@D:/snapshots/guides_bge.snapshot"
docker compose -f docker-compose.prod.yml up -d --build --wait
```

Application : http://localhost:8080. Les réponses sont factices par défaut ; `$env:LLM_MODE="gemini"` avant le `up` active le LLM. Arrêt : `docker compose -f docker-compose.prod.yml down` (sans `-v`, qui effacerait les données).

## Kubernetes (optionnel)

Manifests dans `k8s/`, non testés sur un cluster. Il faut un Ingress Nginx, metrics-server pour le HPA, les images construites, et le snapshot à restaurer dans le Qdrant du cluster.

```bash
kubectl apply -f k8s/00-namespace-config.yaml
kubectl -n survivalops create secret generic survivalops-secrets --from-env-file=.env
kubectl apply -f k8s/
```

## Livrables

- Rapport : [docs/Rapport_Projet_AI_BD_BI.pdf](docs/Rapport_Projet_AI_BD_BI.pdf)
- Présentation : [docs/presentation_soutenance.pptx](docs/presentation_soutenance.pptx)

## Outils : routeur, calculs, graphe, carte

| Question | Outil | Exemple |
|---|---|---|
| Procédure, santé, eau potable | documents (RAG) | « Comment rendre l'eau potable ? » |
| Stocks et besoins | SQL | « Eau pour 150 survivants pendant 30 jours » |
| Déplacement | graphe Neo4j | « Chemin de l'abri Alpha à l'hôpital B » |

La carte et la page ressources sont dans l'interface (onglets). Données fictives : `data/sim/scenario.json`. En développement, lancer aussi Neo4j : `docker compose up -d neo4j`.

### Position et gestion des stocks

- Onglet **Carte** : « Utiliser ma position » (ou clic sur la carte) classe les abris et détaille
  l'itinéraire sûr vers chacun (`POST /api/v1/routes`, position non enregistrée). L'approche jusqu'au
  réseau est à vol d'oiseau et les routes sont celles du scénario fictif, pas un guidage GPS.
- Onglet **Ressources** : ajouter, modifier, supprimer des stocks
  (`GET/POST /api/v1/resources`, `PUT/DELETE /api/v1/resources/{id}`).
- Le nombre de survivants par abri est modifiable (`PUT /api/v1/shelters/{id}/survivors`) ; les
  calculs d'autonomie l'utilisent.
- Ces routes d'écriture n'ont pas d'authentification : l'application doit rester sur `127.0.0.1`.
