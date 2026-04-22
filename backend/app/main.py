"""
FastAPI 应用入口。
所有路由、服务、模型均分布在各自子模块中，此文件只做装配。
"""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv

# load_dotenv 必须在所有本项目模块 import 之前执行，以确保 os.getenv 能读到 .env 值。
env_file_path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=env_file_path, override=True)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .core.database import engine, pg_engine, session_maker
from .db import ensure_default_user, init_db
from .pg_db import init_pg_db
from .routers import agent, auth, chat, folders, notes, rag, supervisor
from .services.embedding import get_local_embedding_model


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db(engine)
    async with session_maker() as session:
        await ensure_default_user(session)
    if pg_engine is not None:
        try:
            await init_pg_db(pg_engine)
        except Exception as exc:
            print(f"[WARN] PostgreSQL init failed, RAG disabled: {exc}")
        try:
            await asyncio.to_thread(get_local_embedding_model)
        except Exception as exc:
            print(f"[WARN] Local embedding model preload failed: {exc}")
    yield


app = FastAPI(title="AI-Augmented PKM API (MVP)", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(folders.router)
app.include_router(notes.router)
app.include_router(chat.router)
app.include_router(agent.router)
app.include_router(rag.router)
app.include_router(supervisor.router)
