# Architecture de SurvivalOps Tunisia

Ce document décrit ce qui est **réalisé**. Les éléments du cadrage non réalisés sont listés à la fin.

## Vue d'ensemble

```mermaid
flowchart TD
    U[Opérateur] --> UI[Frontend React<br/>chat, carte Leaflet, ressources]
    UI -->|HTTP + SSE| API[Backend FastAPI async<br/>Pydantic v2]
    API --> R{Routeur à règles<br/>décision journalisée}
    R --> H[Recherche hybride]
    R --> S[Calculs SQL]
    R --> G[Itinéraire sûr]
    H --> Q[(Qdrant)]
    H --> L[LLM génératif]
    L --> A[Réponse + citations]
    S --> P[(PostgreSQL)]
    G --> N[(Neo4j)]
```

## Les couches

| Couche | Dossier | Rôle | Technologie |
|---|---|---|---|
| Présentation | `frontend/` | Chat avec citations, carte, gestion des ressources | React, Leaflet |
| API | `backend/api/` | Endpoints, streaming SSE, validation | FastAPI async, Pydantic v2 |
| Outils | `backend/agents/` | Routeur, calculs, graphe, itinéraires | expressions régulières, SQLAlchemy, Neo4j |
| Recherche | `app/services/`, `backend/retriever/` | Dense + BM25, fusion RRF, Cross-Encoder | bge-m3, Qdrant |
| Ingestion | `scripts/ingest.py` | PDF → chunks parent-document → embeddings → Qdrant | bge-m3 |

## Les outils

| Outil | Quand le routeur le choisit | Base | Exemple |
|---|---|---|---|
| Documents | Procédure, consigne (choix par défaut) | Qdrant | « Comment purifier l'eau ? » |
| SQL | Quantité, stock, besoin | PostgreSQL | « Eau pour 150 survivants sur 30 jours ? » |
| Itinéraire | Déplacement entre abris et hôpitaux | Neo4j | « Chemin de l'abri Alpha à l'hôpital B » |

Règle : les quantités viennent de SQL et les chemins du graphe, jamais du LLM. Une question appelle un
seul outil.

## Pipeline d'ingestion

```mermaid
flowchart LR
    A[PDF / HTML<br/>data/raw/guides] --> B[Extraction texte]
    B --> C[Chunking<br/>parent-document]
    C --> D[Embeddings bge-m3<br/>]
    D --> E[(Qdrant<br/>métadonnées source/type/page)]
```

## Infrastructure

`docker-compose.yml` (développement) lance Qdrant, PostgreSQL et Neo4j ; `docker-compose.prod.yml`
ajoute le service de recherche, l'API et le frontend. CI : GitHub Actions (ruff, mypy, pytest, build).

## Décisions clés

- **Routeur à règles, pas un agent autonome** : explicable et testable.
- **Interface `find_safe_route`** : sur Neo4j ; une autre implémentation pourrait la remplacer.
- **Qdrant** : voir `choix_base_vectorielle.md`. BM25 est calculé en mémoire par le service de recherche.

## Prévu au cadrage, non réalisé

RAG multimodal, PostGIS, générateur d'événements simulés, combinaison de plusieurs outils par le LLM,
traçage Langfuse.
