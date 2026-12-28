# Rapport de tests (séance 6)

## Commandes

```bash
pip install -r requirements-dev.txt
pytest -v
pytest --cov=backend --cov=app --cov-report=term-missing
ruff check .
ruff format --check .
mypy
```

## Résultat

57 tests réussis, environ 3 secondes, sans Qdrant, PostgreSQL, LLM ni modèle à télécharger.

## Couverture

```
Name                         Stmts   Miss  Cover
------------------------------------------------
app/services/rag_engine.py     105      0   100%
backend/api/__init__.py          0      0   100%
backend/api/config.py           18      0   100%
backend/api/database.py         50      0   100%
backend/api/llm.py              22      0   100%
backend/api/main.py             96      0   100%
backend/api/schemas.py          50      0   100%
------------------------------------------------
TOTAL                          341      0   100%
```

Périmètre mesuré : `backend` et `app`. Les scripts ponctuels de `scripts/` (ingestion, benchmarks, Ragas) ne sont pas couverts, et le frontend n'a pas de tests : la CI vérifie ses types et son build.

## Ce qui est mocké

| Dépendance | Remplacement |
|---|---|
| Qdrant, embeddings, reranker | `MagicMock` (appels synchrones) |
| PostgreSQL | `AsyncMock` pour l'historique, SQLite en mémoire pour les calculs |
| Neo4j | `AsyncMock` |
| LLM (Gemini) | mode `mock` ou `AsyncMock` |
| Réseau HTTP | `httpx.ASGITransport`, en mémoire |

## Limites

Les tests sont déterministes : ils vérifient le code et le protocole SSE, pas la qualité des réponses ni le vrai SQL. La fidélité des réponses se mesure à part, avec Ragas sur `data/benchmark_golden.json`, hors CI (quota et résultats variables).
