import os

from typing import Optional

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, func, select, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(100), unique=True)
    nickname: Mapped[str] = mapped_column(String(100), default="")
    password_hash: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[str] = mapped_column(DateTime, server_default=func.now())
    notes: Mapped[list["Note"]] = relationship(back_populates="user")
    folders: Mapped[list["NoteFolder"]] = relationship(back_populates="user")


class NoteFolder(Base):
    __tablename__ = "note_folders"

    folder_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), index=True)
    folder_name: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[str] = mapped_column(DateTime, server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="folders")
    notes: Mapped[list["Note"]] = relationship(back_populates="folder")


class Note(Base):
    __tablename__ = "notes"

    note_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), index=True)
    folder_id: Mapped[Optional[int]] = mapped_column(ForeignKey("note_folders.folder_id"), index=True, nullable=True)
    note_order: Mapped[int] = mapped_column(default=0, index=True)
    title: Mapped[str] = mapped_column(String(255))
    content_md: Mapped[str] = mapped_column(Text, default="")
    ai_chat_history: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    updated_at: Mapped[str] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
    )
    user: Mapped["User"] = relationship(back_populates="notes")
    folder: Mapped[Optional["NoteFolder"]] = relationship(back_populates="notes")
    chat_sessions: Mapped[list["NoteChatSession"]] = relationship(
        back_populates="note",
        cascade="all, delete-orphan",
    )


class NoteLink(Base):
    __tablename__ = "note_links"

    link_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(index=True)
    source_note_id: Mapped[int] = mapped_column(ForeignKey("notes.note_id"), index=True)
    target_note_id: Mapped[int] = mapped_column(ForeignKey("notes.note_id"), index=True)
    created_at: Mapped[str] = mapped_column(DateTime, server_default=func.now())


class NoteChatSession(Base):
    __tablename__ = "note_chat_sessions"

    session_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    note_id: Mapped[Optional[int]] = mapped_column(ForeignKey("notes.note_id"), index=True, nullable=True)
    user_id: Mapped[int] = mapped_column(index=True)
    session_title: Mapped[str] = mapped_column(String(120), default="新会话")
    assistant_mode: Mapped[str] = mapped_column(String(20), default="dialogue")
    scene_mode: Mapped[str] = mapped_column(String(20), default="study")
    scope: Mapped[str] = mapped_column(String(16), default="note")
    created_at: Mapped[str] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[str] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
    )

    note: Mapped[Optional["Note"]] = relationship(back_populates="chat_sessions")
    messages: Mapped[list["NoteChatMessage"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
    )


class SupervisorAction(Base):
    __tablename__ = "supervisor_actions"

    # 与 MySQL 已有表 note_chat_sessions.session_id 保持同为 BIGINT，否则外键 3780 不兼容
    action_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), index=True)
    session_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("note_chat_sessions.session_id"), index=True)
    action_type: Mapped[str] = mapped_column(String(32))
    target_kind: Mapped[str] = mapped_column(String(16))
    target_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, index=True)
    target_name: Mapped[str] = mapped_column(String(255), default="")
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(16), default="ok")
    created_at: Mapped[Optional[str]] = mapped_column(DateTime, server_default=func.now())


class NoteChatMessage(Base):
    __tablename__ = "note_chat_messages"

    message_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("note_chat_sessions.session_id"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(DateTime, server_default=func.now())

    session: Mapped["NoteChatSession"] = relationship(back_populates="messages")


def get_database_url() -> str:
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError("DATABASE_URL 未设置，请在 backend/.env 中配置。")
    return database_url


def create_engine() -> AsyncEngine:
    return create_async_engine(
        get_database_url(),
        pool_pre_ping=True,
    )


def create_session_maker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def ping_db(engine: AsyncEngine) -> bool:
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return True


async def init_db(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # 兼容已存在旧表：如果 notes 里还没有 ai_chat_history 字段，则自动补齐。
    async with engine.begin() as conn:
        result = await conn.execute(text("SHOW COLUMNS FROM notes LIKE 'ai_chat_history'"))
        column = result.first()
        if column is None:
            await conn.execute(text("ALTER TABLE notes ADD COLUMN ai_chat_history LONGTEXT NULL"))
            await conn.execute(text("UPDATE notes SET ai_chat_history='[]' WHERE ai_chat_history IS NULL"))
            await conn.execute(text("ALTER TABLE notes MODIFY ai_chat_history LONGTEXT NOT NULL"))

    # 兼容已存在旧表：如果 users 里还没有 nickname 字段，则自动补齐。
    async with engine.begin() as conn:
        result = await conn.execute(text("SHOW COLUMNS FROM users LIKE 'nickname'"))
        column = result.first()
        if column is None:
            await conn.execute(text("ALTER TABLE users ADD COLUMN nickname VARCHAR(100) NULL"))
            await conn.execute(text("UPDATE users SET nickname='' WHERE nickname IS NULL"))
            await conn.execute(text("ALTER TABLE users MODIFY nickname VARCHAR(100) NOT NULL"))

    # 兼容已存在旧表：如果 notes 里还没有 folder_id 字段，则自动补齐。
    async with engine.begin() as conn:
        result = await conn.execute(text("SHOW COLUMNS FROM notes LIKE 'folder_id'"))
        column = result.first()
        if column is None:
            await conn.execute(text("ALTER TABLE notes ADD COLUMN folder_id BIGINT NULL"))
            try:
                await conn.execute(text("CREATE INDEX idx_notes_folder_id ON notes(folder_id)"))
            except Exception:
                pass

    # 兼容已存在旧表：如果 notes 里还没有 note_order 字段，则自动补齐。
    async with engine.begin() as conn:
        result = await conn.execute(text("SHOW COLUMNS FROM notes LIKE 'note_order'"))
        column = result.first()
        if column is None:
            await conn.execute(text("ALTER TABLE notes ADD COLUMN note_order INT NOT NULL DEFAULT 0"))
            try:
                await conn.execute(text("CREATE INDEX idx_notes_note_order ON notes(note_order)"))
            except Exception:
                pass

    # 兼容已存在旧表：如果 note_chat_sessions 里还没有 assistant_mode 字段，则自动补齐。
    async with engine.begin() as conn:
        result = await conn.execute(text("SHOW COLUMNS FROM note_chat_sessions LIKE 'assistant_mode'"))
        column = result.first()
        if column is None:
            await conn.execute(
                text("ALTER TABLE note_chat_sessions ADD COLUMN assistant_mode VARCHAR(20) NOT NULL DEFAULT 'dialogue'")
            )

    # 兼容已存在旧表：如果 note_chat_sessions 里还没有 scene_mode 字段，则自动补齐。
    async with engine.begin() as conn:
        result = await conn.execute(text("SHOW COLUMNS FROM note_chat_sessions LIKE 'scene_mode'"))
        column = result.first()
        if column is None:
            await conn.execute(
                text("ALTER TABLE note_chat_sessions ADD COLUMN scene_mode VARCHAR(20) NOT NULL DEFAULT 'study'")
            )

    # 超管模式：note_chat_sessions.scope
    async with engine.begin() as conn:
        result = await conn.execute(text("SHOW COLUMNS FROM note_chat_sessions LIKE 'scope'"))
        if result.first() is None:
            await conn.execute(
                text("ALTER TABLE note_chat_sessions ADD COLUMN scope VARCHAR(16) NOT NULL DEFAULT 'note'")
            )

    # 超管会话：note_id 必须可为 NULL（若表仍是 NOT NULL，仅 MODIFY 会失败，需先删外键再改，见下块）
    async with engine.begin() as conn:
        null_r = await conn.execute(
            text(
                "SELECT IS_NULLABLE FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'note_chat_sessions' AND COLUMN_NAME = 'note_id'"
            )
        )
        null_row = null_r.first()
        if not null_row or (str(null_row[0]).upper() != "YES"):
            fk_r = await conn.execute(
                text(
                    "SELECT CONSTRAINT_NAME FROM information_schema.KEY_COLUMN_USAGE "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'note_chat_sessions' "
                    "AND COLUMN_NAME = 'note_id' AND REFERENCED_TABLE_NAME = 'notes' LIMIT 1"
                )
            )
            fk_name = fk_r.scalar()
            if fk_name:
                # MySQL 要求先删外键，才能把 note_id 改为可空
                await conn.execute(text(f"ALTER TABLE note_chat_sessions DROP FOREIGN KEY `{fk_name}`"))
            # 与 notes.note_id 同类型，避免不兼容
            t_r = await conn.execute(
                text(
                    "SELECT COLUMN_TYPE FROM information_schema.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'notes' AND COLUMN_NAME = 'note_id'"
                )
            )
            note_id_type = t_r.scalar() or "BIGINT"
            await conn.execute(
                text(f"ALTER TABLE note_chat_sessions MODIFY COLUMN note_id {note_id_type} NULL")
            )
            if fk_name:
                await conn.execute(
                    text(
                        "ALTER TABLE note_chat_sessions ADD CONSTRAINT fk_nchat_session_note_id "
                        "FOREIGN KEY (note_id) REFERENCES notes (note_id)"
                    )
                )


async def ensure_default_user(session: AsyncSession) -> None:
    result = await session.execute(select(User).where(User.user_id == 1))
    user = result.scalar_one_or_none()
    if user is None:
        session.add(
            User(
                user_id=1,
                username="default_user",
                nickname="默认用户",
                password_hash="",
            )
        )
        await session.commit()
