"""Graphe des abris et des routes dans Neo4j (backlog M4 et M11)."""

from dataclasses import dataclass

from neo4j import AsyncDriver, AsyncGraphDatabase

from backend.agents.scenario import load_scenario

SEED_PLACES = "UNWIND $places AS p MERGE (n:Place {id: p.id}) SET n += p"
SEED_ROADS = """
UNWIND $roads AS r
MATCH (a:Place {id: r.source}), (b:Place {id: r.target})
MERGE (a)-[road:ROAD]-(b) SET road.km = r.km
"""
# chemin le plus court en km ; le départ peut être en zone infectée, pas la suite
ROUTE = """
MATCH p = (a:Place {id: $origin})-[:ROAD*1..10]-(b:Place {id: $destination})
WHERE all(n IN nodes(p) WHERE single(m IN nodes(p) WHERE m = n))
  AND none(n IN nodes(p)[1..] WHERE n.zone IN $avoid OR n.governorate IN $avoid)
WITH p, reduce(total = 0.0, r IN relationships(p) | total + r.km) AS km
ORDER BY km LIMIT 1
RETURN [n IN nodes(p) | n.id] AS path, km
"""


@dataclass
class Route:
    path: list[str]
    km: float


class SafeRouteGraph:
    def __init__(self, driver: AsyncDriver) -> None:
        self.driver = driver

    @classmethod
    def connect(cls, uri: str, user: str, password: str) -> "SafeRouteGraph":
        return cls(AsyncGraphDatabase.driver(uri, auth=(user, password)))

    async def setup(self) -> None:
        scenario = load_scenario()
        await self.driver.execute_query(SEED_PLACES, places=scenario["places"])
        await self.driver.execute_query(SEED_ROADS, roads=scenario["roads"])

    async def find_safe_route(
        self, origin: str, destination: str, avoid: list[str]
    ) -> Route | None:
        """Interface stable : l'implémentation pourrait passer à PostGIS."""
        records, _, _ = await self.driver.execute_query(
            ROUTE, origin=origin, destination=destination, avoid=avoid
        )
        if not records:
            return None
        return Route(list(records[0]["path"]), float(records[0]["km"]))

    async def ping(self) -> None:
        await self.driver.verify_connectivity()

    async def close(self) -> None:
        await self.driver.close()
