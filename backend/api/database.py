"""Historique conversationnel : SQLAlchemy 2.0 asynchrone + asyncpg."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String, Text, Uuid, func, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, selectinload


class Base(DeclarativeBase):
    pass


class Conversation(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Message(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[UUID] = mapped_column(ForeignKey("chat_sessions.id"), index=True)
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="complete")
    latency_ms: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    citations: Mapped[list["Citation"]] = relationship(cascade="all, delete-orphan")


class Citation(Base):
    __tablename__ = "chat_citations"

    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("chat_messages.id"), index=True)
    doc_id: Mapped[str] = mapped_column(String(200))
    page: Mapped[int]
    score: Mapped[float]


class Store:
    """Accès à la base. Chaque opération ouvre et ferme sa propre session
    (gestionnaire de contexte), même pendant un flux SSE."""

    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine
        self.sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def create_tables(self) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def ping(self) -> bool:
        async with self.sessions() as db:
            await db.execute(text("SELECT 1"))
        return True

    async def add_message(
        self,
        session_id: UUID,
        role: str,
        content: str,
        *,
        status: str = "complete",
        latency_ms: int | None = None,
        citations: list[dict[str, Any]] | None = None,
    ) -> None:
        async with self.sessions.begin() as db:
            if await db.get(Conversation, session_id) is None:
                db.add(Conversation(id=session_id))
                await db.flush()
            db.add(
                Message(
                    session_id=session_id,
                    role=role,
                    content=content,
                    status=status,
                    latency_ms=latency_ms,
                    citations=[
                        Citation(doc_id=c["doc_id"], page=c["page"], score=c["score"])
                        for c in citations or []
                    ],
                )
            )

    async def messages(self, session_id: UUID) -> list[Message]:
        async with self.sessions() as db:
            result = await db.scalars(
                select(Message)
                .where(Message.session_id == session_id)
                .options(selectinload(Message.citations))
                .order_by(Message.id)
            )
            return list(result)
