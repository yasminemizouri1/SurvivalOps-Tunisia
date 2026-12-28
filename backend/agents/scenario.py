"""Lecture du scénario fictif (source unique pour SQL, Neo4j et la carte)."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, cast

# unité imposée pour les types utilisés par les calculs ; ici car ce module n'a aucune
# dépendance : les schémas sont aussi importés par le service de recherche, sans SQLAlchemy
UNITS = {"eau": "L", "nourriture": "rations"}

SCENARIO_FILE = Path(__file__).resolve().parents[2] / "data" / "sim" / "scenario.json"


@lru_cache
def load_scenario() -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(SCENARIO_FILE.read_text(encoding="utf-8")))


def place_names() -> dict[str, str]:
    return {p["id"]: p["name"] for p in load_scenario()["places"]}
