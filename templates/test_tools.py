"""Tests des outils : routeur (50 questions), calculs SQL, graphe et réponses."""

import json
from collections.abc import AsyncIterator
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from conftest import sse_events
from sqlalchemy.ext.asyncio import create_async_engine

from backend.agents import graph as graph_module
from backend.agents.graph import Route, SafeRouteGraph
from backend.agents.inventory import Inventory
from backend.agents.router import route
from backend.agents.scenario import load_scenario
from backend.agents.tools import graph_answer, sql_answer
from backend.api.main import app

QUESTIONS = json.loads(
    (Path(__file__).parents[1] / "data" / "router_questions.json").read_text(encoding="utf-8")
)


# --- routeur ----------------------------------------------------------------


def test_precision_du_routeur() -> None:
    errors = [q["question"] for q in QUESTIONS if route(q["question"]).tool != q["tool"]]
    assert len(QUESTIONS) == 50
    assert 1 - len(errors) / len(QUESTIONS) >= 0.9, errors


def test_parametres_extraits() -> None:
    decision = route("Nous sommes 150 survivants, combien d'eau pour 30 jours ?")
    assert (decision.people, decision.days) == (150, 30)
    decision = route("Chemin de l'hôpital B à l'abri Alpha en évitant Le Bardo")
    assert decision.places == ["hopital-b", "alpha"]
    assert decision.avoid == ["Le Bardo"]


def test_scenario_conforme_au_backlog() -> None:
    scenario = load_scenario()
    assert len(scenario["places"]) >= 10
    assert len(scenario["roads"]) >= 20


# --- SQL, sur une base en mémoire ---------------------------------------------


@pytest.fixture
async def inventory() -> AsyncIterator[Inventory]:
    engine = create_async_engine("sqlite+aiosqlite://")
    tool = Inventory(engine)
    await tool.setup()
    await tool.setup()  # rejouable : aucun doublon
    yield tool
    await engine.dispose()


async def test_besoins_de_reference(inventory: Inventory) -> None:
    needs = {n.type: n for n in await inventory.needs(150, 30)}
    assert needs["eau"].need == pytest.approx(17032.5)
    assert needs["eau"].stock == 6000
    assert needs["nourriture"].need == 4500
    assert needs["eau"].autonomy_days == pytest.approx(6000 / (150 * 3.785))


async def test_reponse_sql(inventory: Inventory) -> None:
    text = await sql_answer(route("Eau pour 150 survivants pendant 30 jours"), inventory)
    assert "17 032,5 L" in text
    assert "il manque 11 032,5" in text
    stocks = await sql_answer(route("Quel est l'état des stocks ?"), inventory)
    assert "210 personnes" in stocks  # somme des survivants du scénario
    assert (await inventory.stocks())[0] == {"type": "eau", "unit": "L", "quantity": 6000.0}
    decision = route("besoins en eau pour 0 personnes, état des stocks")
    zero = await sql_answer(decision, inventory)
    assert "210" in zero  # « 0 » est ignoré au profit du total connu


# --- graphe, pilote Neo4j mocké ----------------------------------------------


def fake_driver(records: list[dict[str, object]]) -> AsyncMock:
    driver = AsyncMock()
    driver.execute_query.return_value = (records, None, None)
    return driver


async def test_itineraire() -> None:
    driver = fake_driver([{"path": ["alpha", "hopital-b"], "km": 12}])
    found = await SafeRouteGraph(driver).find_safe_route("alpha", "hopital-b", ["Le Bardo"])
    assert found == Route(["alpha", "hopital-b"], 12.0)
    assert driver.execute_query.await_args.kwargs["avoid"] == ["Le Bardo"]
    assert await SafeRouteGraph(fake_driver([])).find_safe_route("a", "b", []) is None


async def test_reponse_graphe() -> None:
    graph = AsyncMock()
    graph.find_safe_route.side_effect = lambda o, d, a: Route([o, d], 3 if d == "hopital-c" else 9)
    text, best = await graph_answer(route("Hôpital le plus proche de l'abri Alpha"), graph)
    assert best is not None and best.path == ["alpha", "hopital-c"]
    assert "Abri Alpha → Hôpital C" in text and "Le Bardo" in text

    graph.find_safe_route.side_effect = None
    graph.find_safe_route.return_value = None
    text, best = await graph_answer(route("Chemin de l'abri Alpha à l'hôpital B"), graph)
    assert best is None and "Aucun itinéraire" in text
    text, _ = await graph_answer(route("Comment aller à un hôpital ?"), graph)
    assert "point de départ" in text


async def test_connexion_et_initialisation(monkeypatch: pytest.MonkeyPatch) -> None:
    driver = AsyncMock()
    factory = MagicMock()
    factory.driver.return_value = driver
    monkeypatch.setattr(graph_module, "AsyncGraphDatabase", factory)
    graph = SafeRouteGraph.connect("bolt://x", "u", "p")
    await graph.setup()
    await graph.ping()
    await graph.close()
    assert driver.execute_query.await_count == 2
    driver.verify_connectivity.assert_awaited_once()


# --- API ----------------------------------------------------------------------


async def test_question_sql_dans_le_flux(
    client: httpx.AsyncClient, inventory: Inventory, search_engine: MagicMock, store: AsyncMock
) -> None:
    app.state.inventory = inventory
    question = {"prompt": "Eau pour 150 survivants pendant 30 jours"}
    events = sse_events((await client.post("/api/v1/chat/stream", json=question)).text)
    assert events[2] == {"type": "tool", "tool": "sql", "path": []}
    assert "17 032,5" in "".join(e.get("content", "") for e in events)
    assert events[-1]["type"] == "done"
    search_engine.retrieve.assert_not_called()
    assert store.add_message.await_count == 2


async def test_question_graphe_dans_le_flux(client: httpx.AsyncClient) -> None:
    app.state.graph = AsyncMock()
    app.state.graph.find_safe_route.return_value = Route(["alpha", "hopital-b"], 17.0)
    question = {"prompt": "Chemin de l'abri Alpha à l'hôpital B"}
    events = sse_events((await client.post("/api/v1/chat/stream", json=question)).text)
    assert events[2]["path"] == ["alpha", "hopital-b"]


async def test_carte(client: httpx.AsyncClient, inventory: Inventory) -> None:
    app.state.inventory = inventory
    body = (await client.get("/api/v1/map")).json()
    assert len(body["places"]) == 14
    assert body["infected_zones"] == ["Le Bardo"]
    assert body["resources"][0]["quantity"] == 6000


# --- position et ressources ----------------------------------------------------


async def test_itineraires_depuis_ma_position(client: httpx.AsyncClient) -> None:
    app.state.graph = AsyncMock()
    app.state.graph.find_safe_route.side_effect = lambda o, d, a: Route([o, d], 5)
    body = (await client.post("/api/v1/routes", json={"lat": 36.935, "lon": 10.18})).json()
    assert len(body) == 10
    assert body[0] == {"shelter_id": "alpha", "path": ["alpha"], "approach_km": 0, "total_km": 0}
    # abri en zone infectée : classé en dernier, sans itinéraire
    assert body[-1]["shelter_id"] == "kilo" and body[-1]["path"] == []

    app.state.graph.find_safe_route.side_effect = RuntimeError("hors service")
    response = await client.post("/api/v1/routes", json={"lat": 36.8, "lon": 10.2})
    assert response.status_code == 503
    bad = await client.post("/api/v1/routes", json={"lat": 200, "lon": 10})
    assert bad.status_code == 422


async def test_modifier_les_ressources(client: httpx.AsyncClient, inventory: Inventory) -> None:
    app.state.inventory = inventory
    water = {"type": "Eau", "quantity": 500, "unit": "L"}
    created = await client.post("/api/v1/resources", json=water)
    assert created.status_code == 201
    url = f"/api/v1/resources/{created.json()['id']}"
    assert (await inventory.needs(1, 1))[0].stock == 6500

    assert (await client.put(url, json={**water, "quantity": 100})).status_code == 200
    assert (await inventory.needs(1, 1))[0].stock == 6100
    assert len((await client.get("/api/v1/resources")).json()) == 4

    assert (await client.delete(url)).status_code == 204
    assert (await client.delete(url)).status_code == 404
    assert (await client.put(url, json=water)).status_code == 404
    for invalid in ({**water, "unit": "kg"}, {**water, "quantity": -1}):
        assert (await client.post("/api/v1/resources", json=invalid)).status_code == 422

    for row in await inventory.entries():
        if row["type"] == "eau":
            await inventory.remove(int(row["id"]))
    assert (await inventory.needs(10, 1))[0].stock == 0


async def test_modifier_les_survivants(client: httpx.AsyncClient, inventory: Inventory) -> None:
    app.state.inventory = inventory
    url = "/api/v1/shelters/alpha/survivors"
    for count in (100, 90):  # la seconde saisie remplace la première
        assert (await client.put(url, json={"survivors": count})).status_code == 204
    places = (await client.get("/api/v1/map")).json()["places"]
    assert next(p for p in places if p["id"] == "alpha")["survivors"] == 90
    assert "260 personnes" in await sql_answer(route("état des stocks"), inventory)

    assert (await client.put(url, json={"survivors": -1})).status_code == 422
    for unknown in ("zulu", "hopital-a"):
        response = await client.put(f"/api/v1/shelters/{unknown}/survivors", json={"survivors": 1})
        assert response.status_code == 404
