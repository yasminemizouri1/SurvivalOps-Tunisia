"""Réponses des outils SQL et graphe : texte construit à partir des données, sans LLM."""

from backend.agents.graph import Route, SafeRouteGraph
from backend.agents.inventory import RATIONS, WATER_L, Inventory
from backend.agents.router import Decision
from backend.agents.scenario import load_scenario, place_names


def fmt(value: float) -> str:
    return f"{value:,.1f}".replace(",", " ").replace(".", ",").removesuffix(",0")


async def sql_answer(decision: Decision, inventory: Inventory) -> str:
    people = decision.people or sum((await inventory.survivors()).values())
    if people <= 0:
        return "Le nombre de personnes doit être supérieur à zéro."
    days = decision.days or 1
    lines = [f"Calcul sur les stocks (scénario fictif), pour {people} personnes."]
    for need in await inventory.needs(people, days):
        line = f"{need.type.capitalize()} : stock {fmt(need.stock)} {need.unit}"
        if decision.days:
            missing = need.need - need.stock
            verdict = f"il manque {fmt(missing)}" if missing > 0 else "stock suffisant"
            line += f", besoin pour {days} jours {fmt(need.need)} {need.unit}, {verdict}"
        lines.append(f"{line}, autonomie {fmt(need.autonomy_days)} jours.")
    lines.append(
        f"Base de calcul : {fmt(WATER_L * 1000)} mL d'eau et {fmt(RATIONS)} ration "
        "par personne et par jour."
    )
    return "\n".join(lines)


async def graph_answer(decision: Decision, graph: SafeRouteGraph) -> tuple[str, Route | None]:
    places = {p["id"]: p for p in load_scenario()["places"]}
    if not decision.places:
        return "Précisez le point de départ, par exemple « de l'abri Alpha à l'hôpital B ».", None
    origin = decision.places[0]
    if len(decision.places) > 1:
        targets = [decision.places[1]]
    else:  # pas de destination : l'hôpital accessible le plus proche
        targets = [i for i, p in places.items() if p["kind"] == "hopital" and i != origin]
    avoid = sorted(set(load_scenario()["infected_zones"]) | set(decision.avoid))
    routes = [await graph.find_safe_route(origin, target, avoid) for target in targets]
    best = min((r for r in routes if r), key=lambda r: r.km, default=None)
    zones = ", ".join(avoid)
    if best is None:
        return f"Aucun itinéraire sûr trouvé en évitant : {zones}.", None
    names = place_names()
    steps = " → ".join(names[i] for i in best.path)
    return (
        f"Itinéraire sûr (scénario fictif) : {steps}.\n"
        f"Distance : {fmt(best.km)} km. Zones évitées : {zones}."
    ), best
