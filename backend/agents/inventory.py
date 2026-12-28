"""Stocks et besoins (backlog M3) : tous les chiffres sont calculés par SQL, jamais par un LLM."""

from dataclasses import dataclass

from sqlalchemy import (
    Boolean,
    Column,
    Integer,
    MetaData,
    Numeric,
    Table,
    Text,
    delete,
    func,
    insert,
    select,
    text,
    true,
    update,
)
from sqlalchemy.ext.asyncio import AsyncEngine

from backend.agents.scenario import UNITS, load_scenario

# besoins par personne et par jour
WATER_L = 3.785  # 1 gallon (Ready.gov)
RATIONS = 1.0

# mêmes tables que backend/sql/init.sql
metadata = MetaData()
resources = Table(
    "resources",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("type", Text, nullable=False),
    Column("quantity", Numeric, nullable=False),
    Column("unit", Text, nullable=False),
)
shelters = Table(
    "shelters",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("name", Text, nullable=False),
    Column("governorate", Text, nullable=False),
    Column("capacity", Integer, nullable=False),
    Column("risk_level", Text),
    Column("is_fictional", Boolean, nullable=False, server_default=true()),
)

# table séparée : aucune migration d'une base déjà créée
occupancy = Table(
    "occupancy",
    metadata,
    Column("shelter_id", Text, primary_key=True),
    Column("survivors", Integer, nullable=False),
)

NEEDS_SQL = text("""
    SELECT type, unit, SUM(quantity) AS stock,
           CAST(:people AS NUMERIC) * :days * CASE type WHEN 'eau' THEN CAST(:water AS NUMERIC)
                                               ELSE CAST(:rations AS NUMERIC) END AS need,
           SUM(quantity) / (CAST(:people AS NUMERIC) * CASE type WHEN 'eau'
               THEN CAST(:water AS NUMERIC) ELSE CAST(:rations AS NUMERIC) END) AS autonomy
    FROM resources
    WHERE type IN ('eau', 'nourriture')
    GROUP BY type, unit
    ORDER BY type
""")


@dataclass
class Need:
    type: str
    unit: str
    stock: float
    need: float
    autonomy_days: float


class Inventory:
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    async def setup(self) -> None:
        """Crée les tables et insère le scénario si elles sont vides."""
        scenario = load_scenario()
        async with self.engine.begin() as db:
            await db.run_sync(metadata.create_all)
            if not await db.scalar(select(func.count()).select_from(resources)):
                await db.execute(insert(resources), scenario["resources"])
            if not await db.scalar(select(func.count()).select_from(shelters)):
                await db.execute(
                    insert(shelters),
                    [
                        {k: p[k] for k in ("name", "governorate", "capacity", "risk_level")}
                        for p in scenario["places"]
                        if p["kind"] == "abri"
                    ],
                )

    async def needs(self, people: int, days: int) -> list[Need]:
        params = {"people": people, "days": days, "water": WATER_L, "rations": RATIONS}
        async with self.engine.connect() as db:
            rows = (await db.execute(NEEDS_SQL, params)).mappings().all()
        found = {
            r["type"]: Need(
                r["type"], r["unit"], float(r["stock"]), float(r["need"]), float(r["autonomy"])
            )
            for r in rows
        }
        # un type entièrement supprimé reste affiché, avec un stock nul
        per_day = {"eau": WATER_L, "nourriture": RATIONS}
        return [
            found.get(t, Need(t, unit, 0.0, people * days * per_day[t], 0.0))
            for t, unit in UNITS.items()
        ]

    async def entries(self) -> list[dict[str, str | float | int]]:
        query = select(resources).order_by(resources.c.type, resources.c.id)
        async with self.engine.connect() as db:
            rows = (await db.execute(query)).mappings().all()
        return [{**r, "quantity": float(r["quantity"])} for r in rows]

    async def add(self, kind: str, quantity: float, unit: str) -> int:
        statement = (
            insert(resources)
            .values(type=kind, quantity=quantity, unit=unit)
            .returning(resources.c.id)
        )
        async with self.engine.begin() as db:
            return int((await db.execute(statement)).scalar_one())

    async def update(self, resource_id: int, kind: str, quantity: float, unit: str) -> bool:
        statement = (
            update(resources)
            .where(resources.c.id == resource_id)
            .values(type=kind, quantity=quantity, unit=unit)
        )
        async with self.engine.begin() as db:
            return (await db.execute(statement)).rowcount > 0

    async def remove(self, resource_id: int) -> bool:
        async with self.engine.begin() as db:
            statement = delete(resources).where(resources.c.id == resource_id)
            return (await db.execute(statement)).rowcount > 0

    async def survivors(self) -> dict[str, int]:
        """Survivants par abri : valeur du scénario, remplacée par la saisie."""
        counts = {p["id"]: p["survivors"] for p in load_scenario()["places"] if p["kind"] == "abri"}
        async with self.engine.connect() as db:
            rows = (await db.execute(select(occupancy))).all()
        counts.update({i: n for i, n in rows if i in counts})
        return counts

    async def set_survivors(self, shelter_id: str, count: int) -> bool:
        if shelter_id not in await self.survivors():
            return False
        async with self.engine.begin() as db:
            await db.execute(delete(occupancy).where(occupancy.c.shelter_id == shelter_id))
            await db.execute(insert(occupancy).values(shelter_id=shelter_id, survivors=count))
        return True

    async def stocks(self) -> list[dict[str, str | float]]:
        query = (
            select(resources.c.type, resources.c.unit, func.sum(resources.c.quantity))
            .group_by(resources.c.type, resources.c.unit)
            .order_by(resources.c.type)
        )
        async with self.engine.connect() as db:
            rows = (await db.execute(query)).all()
        return [{"type": t, "unit": u, "quantity": float(q)} for t, u, q in rows]
