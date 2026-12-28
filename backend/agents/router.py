"""Routeur à règles (backlog M5) : documents (rag), calcul (sql) ou graphe (graph).

Contrôlé et explicable : chaque décision porte la règle qui l'a prise.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Literal

from backend.agents.scenario import load_scenario

Tool = Literal["rag", "sql", "graph"]

PEOPLE = re.compile(r"(\d+)\s*(?:survivants|personnes|refugies)")
DAYS = re.compile(r"(\d+)\s*jours?")
MOVE = re.compile(
    r"chemin|itineraire|trajet|\broute\b|aller|rejoindre|evacuer|acceder|se rendre"
    r"|distance|plus proche|transferer|emmener|conduire"
)
PLACE = re.compile(r"\babri\b|hopital")
SUPPLY = re.compile(r"\beau\b|nourriture|vivres|rations?|besoins?|tenir|autonomie|stocks?")
INVENTORY = re.compile(
    r"\bstocks?\b|inventaire|autonomie|(?:nos|notre) (?:reserves?|vivres|rations|eau|nourriture)"
    r"|avons[- ]nous|reste[- ]t[- ]il|pouvons[- ]nous tenir|nos survivants"
)


@dataclass
class Decision:
    tool: Tool
    reason: str
    people: int | None = None
    days: int | None = None
    places: list[str] = field(default_factory=list)  # dans l'ordre de la question
    avoid: list[str] = field(default_factory=list)


def normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.lower().replace("’", "'"))
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


def find_places(question: str) -> list[str]:
    """Reconnaît « abri alpha », « abri A », « hôpital B »."""
    found: list[tuple[int, str]] = []
    for place in load_scenario()["places"]:
        kind, short = normalize(place["name"]).split()
        pattern = rf"\b{kind}\s+(?:{short}|{short[0]})\b"
        match = re.search(pattern, question)
        if match:
            found.append((match.start(), place["id"]))
    return [place_id for _, place_id in sorted(found)]


def find_avoided(question: str) -> list[str]:
    match = re.search(r"evit\w*|sans passer", question)
    if not match:
        return []
    tail = question[match.end() :]
    names = {p[key] for p in load_scenario()["places"] for key in ("zone", "governorate")}
    return sorted(n for n in names if re.search(rf"\b{re.escape(normalize(n))}\b", tail))


def route(question: str) -> Decision:
    q = normalize(question)
    people = PEOPLE.search(q)
    days = DAYS.search(q)
    places = find_places(q)
    decision = Decision(
        "rag",
        "aucune règle de calcul ni de déplacement",
        people=int(people[1]) if people else None,
        days=int(days[1]) if days else None,
        places=places,
        avoid=find_avoided(q),
    )
    if (MOVE.search(q) and PLACE.search(q)) or len(places) >= 2:
        decision.tool, decision.reason = "graph", "déplacement vers un abri ou un hôpital"
    elif people and SUPPLY.search(q):
        decision.tool, decision.reason = "sql", "besoin chiffré pour un nombre de personnes"
    elif INVENTORY.search(q):
        decision.tool, decision.reason = "sql", "question sur les stocks"
    return decision
