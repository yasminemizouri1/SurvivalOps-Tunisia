"""Itinéraires sûrs depuis la position de l'utilisateur vers chaque abri.

La position n'est ni enregistrée ni journalisée.
"""

from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt
from typing import Any

from backend.agents.graph import SafeRouteGraph
from backend.agents.scenario import load_scenario

ENTRY_CANDIDATES = 3  # points d'entrée du réseau essayés autour de la position


@dataclass
class ShelterRoute:
    shelter_id: str
    path: list[str]  # vide : aucun itinéraire sûr
    approach_km: float | None = None  # à vol d'oiseau jusqu'au premier lieu
    total_km: float | None = None


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    dlat, dlon = radians(lat2 - lat1), radians(lon2 - lon1)
    h = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


async def routes_to_shelters(graph: SafeRouteGraph, lat: float, lon: float) -> list[ShelterRoute]:
    scenario = load_scenario()
    avoid: list[str] = sorted(scenario["infected_zones"])

    def safe(place: dict[str, Any]) -> bool:
        return place["zone"] not in avoid and place["governorate"] not in avoid

    distances = {p["id"]: haversine_km(lat, lon, p["lat"], p["lon"]) for p in scenario["places"]}
    entries = sorted((p["id"] for p in scenario["places"] if safe(p)), key=lambda i: distances[i])[
        :ENTRY_CANDIDATES
    ]

    results: list[ShelterRoute] = []
    for shelter in (p for p in scenario["places"] if p["kind"] == "abri"):
        target = shelter["id"]
        best = ShelterRoute(target, [])
        for entry in entries if safe(shelter) else []:
            if entry == target:
                path, km = [target], 0.0
            elif found := await graph.find_safe_route(entry, target, avoid):
                path, km = found.path, found.km
            else:
                continue
            total = distances[entry] + km
            if best.total_km is None or total < best.total_km:
                best = ShelterRoute(target, path, round(distances[entry], 1), round(total, 1))
        results.append(best)
    return sorted(results, key=lambda r: (r.total_km is None, r.total_km or 0))
