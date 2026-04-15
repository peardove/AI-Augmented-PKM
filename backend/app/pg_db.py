"""
PostgreSQL + pgvector：与 MySQL 业务库并行，用于后续 RAG 向量检索。
表结构与 MySQL 的 notes 通过 note_id 逻辑关联（不做跨库外键）。
"""

import os
from datetime import datetime
from typing import Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, Integer, Text, func, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class PGBase(DeclarativeBase):
    pass


def _embedding_dim() -> int:
    raw = os.getenv("EMBEDDING_DIM", "1536").strip()
    try:
        return max(1, int(raw))
    except ValueError:
        return 1536


def embedding_vector_type():
    """动态维度，便于与所选 embedding 模型一致。"""
    return Vector(_embedding_dim())


class NoteEmbeddingChunk(PGBase):
    """单条笔记切分后的文本块及其向量（后续 RAG 写入）。"""

    __tablename__ = "note_embedding_chunks"

    chunk_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    note_id: Mapped[int] = mapped_column(Integer, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)
    content: Mapped[str] = mapped_column(Text, default="")
    embedding: Mapped[Optional[list[float]]] = mapped_column(embedding_vector_type(), nullable=True)
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )


def pg_enabled() -> bool:
    return os.getenv("PG_ENABLE", "").strip().lower() in ("1", "true", "yes", "on")


def get_pg_database_url() -> str:
    url = os.getenv("PG_DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("PG_DATABASE_URL 未设置，请在 backend/.env 中配置 PostgreSQL 连接串。")
    return url


def create_pg_engine() -> AsyncEngine:
    return create_async_engine(
        get_pg_database_url(),
        pool_pre_ping=True,
    )


def create_pg_session_maker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def ping_pg(engine: AsyncEngine) -> bool:
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return True


async def check_pgvector_extension(engine: AsyncEngine) -> bool:
    async with engine.connect() as conn:
        result = await conn.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector') AS ok"
            )
        )
        row = result.first()
        return bool(row and row[0])


async def init_pg_db(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(PGBase.metadata.create_all)
