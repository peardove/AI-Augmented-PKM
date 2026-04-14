import os
import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import AsyncOpenAI
from pydantic import BaseModel
from sqlalchemy import desc, func, select

from .db import (
    Note,
    NoteChatMessage,
    NoteChatSession,
    create_engine,
    create_session_maker,
    ensure_default_user,
    init_db,
    ping_db,
)


env_file_path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=env_file_path, override=True)

engine = create_engine()
session_maker = create_session_maker(engine)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db(engine)
    async with session_maker() as session:
        await ensure_default_user(session)
    yield


app = FastAPI(title="AI-Augmented PKM API (MVP)", lifespan=lifespan)

frontend_origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").strip()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

FIXED_USER_ID = 1


class NoteCreateRequest(BaseModel):
    title: str = "未命名笔记"
    content_md: str = ""


class NoteUpdateRequest(BaseModel):
    title: str
    content_md: str


class ChatMessage(BaseModel):
    role: str
    content: str


class AgentChatRequest(BaseModel):
    messages: list[ChatMessage]
    current_note_content: str


class ChatHistoryRequest(BaseModel):
    messages: list[ChatMessage]


class ChatSessionCreateRequest(BaseModel):
    session_title: str = "新会话"


class ChatSessionMessagesUpdateRequest(BaseModel):
    messages: list[ChatMessage]


class ChatSessionRenameRequest(BaseModel):
    session_title: str


class ChatSessionAutoTitleRequest(BaseModel):
    messages: list[ChatMessage]
    force: bool = False


@app.get("/api/health")
async def health():
    return {"ok": True}


@app.get("/api/db/ping")
async def db_ping():
    await ping_db(engine)
    return {"ok": True, "db": "mysql"}


@app.get("/api/notes")
async def get_notes():
    async with session_maker() as session:
        result = await session.execute(
            select(Note).where(Note.user_id == FIXED_USER_ID).order_by(desc(Note.updated_at))
        )
        notes = result.scalars().all()
        return [
            {
                "note_id": note.note_id,
                "title": note.title,
                "updated_at": note.updated_at.isoformat() if note.updated_at else None,
            }
            for note in notes
        ]


@app.post("/api/notes")
async def create_note(payload: NoteCreateRequest):
    async with session_maker() as session:
        note = Note(
            user_id=FIXED_USER_ID,
            title=payload.title.strip() or "未命名笔记",
            content_md=payload.content_md,
        )
        session.add(note)
        await session.commit()
        await session.refresh(note)
        return {
            "note_id": note.note_id,
            "title": note.title,
            "content_md": note.content_md,
            "updated_at": note.updated_at.isoformat() if note.updated_at else None,
        }


@app.get("/api/notes/{note_id}")
async def get_note(note_id: int):
    async with session_maker() as session:
        result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == FIXED_USER_ID)
        )
        note = result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")
        return {
            "note_id": note.note_id,
            "title": note.title,
            "content_md": note.content_md,
            "updated_at": note.updated_at.isoformat() if note.updated_at else None,
        }


@app.put("/api/notes/{note_id}")
async def update_note(note_id: int, payload: NoteUpdateRequest):
    async with session_maker() as session:
        result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == FIXED_USER_ID)
        )
        note = result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")

        note.title = payload.title.strip() or "未命名笔记"
        note.content_md = payload.content_md
        await session.commit()
        await session.refresh(note)
        return {
            "note_id": note.note_id,
            "title": note.title,
            "content_md": note.content_md,
            "updated_at": note.updated_at.isoformat() if note.updated_at else None,
        }


@app.delete("/api/notes/{note_id}")
async def delete_note(note_id: int):
    async with session_maker() as session:
        result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == FIXED_USER_ID)
        )
        note = result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")

        await session.delete(note)
        await session.commit()
        return {"ok": True}


@app.get("/api/notes/{note_id}/chat-sessions")
async def get_chat_sessions(note_id: int):
    async with session_maker() as session:
        note_result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == FIXED_USER_ID)
        )
        note = note_result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")

        result = await session.execute(
            select(NoteChatSession)
            .where(NoteChatSession.note_id == note_id, NoteChatSession.user_id == FIXED_USER_ID)
            .order_by(desc(NoteChatSession.updated_at))
        )
        sessions = result.scalars().all()
        return [
            {
                "session_id": item.session_id,
                "session_title": item.session_title,
                "updated_at": item.updated_at.isoformat() if item.updated_at else None,
            }
            for item in sessions
        ]


@app.post("/api/notes/{note_id}/chat-sessions")
async def create_chat_session(note_id: int, payload: ChatSessionCreateRequest):
    async with session_maker() as session:
        note_result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == FIXED_USER_ID)
        )
        note = note_result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")

        chat_session = NoteChatSession(
            note_id=note_id,
            user_id=FIXED_USER_ID,
            session_title=payload.session_title.strip() or "新会话",
        )
        session.add(chat_session)
        await session.commit()
        await session.refresh(chat_session)
        return {
            "session_id": chat_session.session_id,
            "session_title": chat_session.session_title,
            "updated_at": chat_session.updated_at.isoformat() if chat_session.updated_at else None,
        }


@app.put("/api/chat-sessions/{session_id}")
async def rename_chat_session(session_id: int, payload: ChatSessionRenameRequest):
    async with session_maker() as session:
        result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == FIXED_USER_ID,
            )
        )
        chat_session = result.scalar_one_or_none()
        if chat_session is None:
            raise HTTPException(status_code=404, detail="会话不存在")

        chat_session.session_title = payload.session_title.strip() or "未命名会话"
        chat_session.updated_at = func.now()
        await session.commit()
        await session.refresh(chat_session)
        return {
            "session_id": chat_session.session_id,
            "session_title": chat_session.session_title,
            "updated_at": chat_session.updated_at.isoformat() if chat_session.updated_at else None,
        }


@app.delete("/api/chat-sessions/{session_id}")
async def delete_chat_session(session_id: int):
    async with session_maker() as session:
        result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == FIXED_USER_ID,
            )
        )
        chat_session = result.scalar_one_or_none()
        if chat_session is None:
            raise HTTPException(status_code=404, detail="会话不存在")

        await session.delete(chat_session)
        await session.commit()
        return {"ok": True}


@app.post("/api/chat-sessions/{session_id}/auto-title")
async def auto_title_chat_session(session_id: int, payload: ChatSessionAutoTitleRequest):
    async with session_maker() as session:
        result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == FIXED_USER_ID,
            )
        )
        chat_session = result.scalar_one_or_none()
        if chat_session is None:
            raise HTTPException(status_code=404, detail="会话不存在")

        current_title = (chat_session.session_title or "").strip()
        auto_named = current_title.startswith("会话") or current_title in {"新会话", "未命名会话"}
        if not payload.force and not auto_named:
            return {
                "session_id": chat_session.session_id,
                "session_title": chat_session.session_title,
                "skipped": True,
            }

        client = build_openai_client()
        model_name = os.getenv("LLM_MODEL", "deepseek-chat").strip()
        compact_messages = payload.messages[-8:] if payload.messages else []
        messages_text = "\n".join(
            [f"{item.role}: {item.content}" for item in compact_messages]
        )

        response = await client.chat.completions.create(
            model=model_name,
            stream=False,
            temperature=0.2,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "你是会话标题生成器。请根据对话内容生成一个8到12个中文字符的会话标题。"
                        "只返回标题本身，不要标点，不要解释。"
                    ),
                },
                {"role": "user", "content": messages_text or "新会话"},
            ],
        )
        raw_title = (response.choices[0].message.content or "").strip()
        clean_title = "".join(raw_title.splitlines()).strip("：:，,。.!！？? ")
        if not clean_title:
            clean_title = "智能会话"
        if len(clean_title) > 12:
            clean_title = clean_title[:12]

        chat_session.session_title = clean_title
        chat_session.updated_at = func.now()
        await session.commit()
        await session.refresh(chat_session)
        return {
            "session_id": chat_session.session_id,
            "session_title": chat_session.session_title,
            "skipped": False,
        }


@app.get("/api/chat-sessions/{session_id}/messages")
async def get_chat_session_messages(session_id: int):
    async with session_maker() as session:
        session_result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == FIXED_USER_ID,
            )
        )
        chat_session = session_result.scalar_one_or_none()
        if chat_session is None:
            raise HTTPException(status_code=404, detail="会话不存在")

        msg_result = await session.execute(
            select(NoteChatMessage)
            .where(NoteChatMessage.session_id == session_id)
            .order_by(NoteChatMessage.created_at.asc())
        )
        messages = msg_result.scalars().all()
        return {
            "session_id": chat_session.session_id,
            "session_title": chat_session.session_title,
            "messages": [
                {"role": item.role, "content": item.content}
                for item in messages
            ],
        }


@app.put("/api/chat-sessions/{session_id}/messages")
async def update_chat_session_messages(session_id: int, payload: ChatSessionMessagesUpdateRequest):
    async with session_maker() as session:
        session_result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == FIXED_USER_ID,
            )
        )
        chat_session = session_result.scalar_one_or_none()
        if chat_session is None:
            raise HTTPException(status_code=404, detail="会话不存在")

        await session.execute(
            NoteChatMessage.__table__.delete().where(NoteChatMessage.session_id == session_id)
        )
        for msg in payload.messages:
            session.add(
                NoteChatMessage(
                    session_id=session_id,
                    role=msg.role,
                    content=msg.content,
                )
            )

        chat_session.updated_at = func.now()
        await session.commit()
        return {"ok": True}


@app.get("/api/notes/{note_id}/chat-history")
async def get_note_chat_history(note_id: int):
    async with session_maker() as session:
        result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == FIXED_USER_ID)
        )
        note = result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")

        try:
            messages = json.loads(note.ai_chat_history or "[]")
            if not isinstance(messages, list):
                messages = []
        except json.JSONDecodeError:
            messages = []
        return {"messages": messages}


@app.put("/api/notes/{note_id}/chat-history")
async def update_note_chat_history(note_id: int, payload: ChatHistoryRequest):
    async with session_maker() as session:
        result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == FIXED_USER_ID)
        )
        note = result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")

        note.ai_chat_history = json.dumps(
            [{"role": msg.role, "content": msg.content} for msg in payload.messages],
            ensure_ascii=False,
        )
        await session.commit()
        return {"ok": True}


def build_openai_client() -> AsyncOpenAI:
    llm_api_key = os.getenv("LLM_API_KEY", "").strip()
    llm_base_url = os.getenv("LLM_BASE_URL", "").strip()
    if not llm_api_key or not llm_base_url:
        raise HTTPException(
            status_code=500,
            detail="LLM_API_KEY 或 LLM_BASE_URL 未配置，请先检查 backend/.env",
        )
    return AsyncOpenAI(api_key=llm_api_key, base_url=llm_base_url)


def sse_event(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


@app.post("/api/agent/chat")
async def agent_chat(payload: AgentChatRequest):
    client = build_openai_client()
    model_name = os.getenv("LLM_MODEL", "deepseek-chat").strip()
    system_prompt = (
        "你是一个智能伴写助手。请优先依据用户提供的笔记内容回答问题或进行润色、总结。"
        "如果用户问题与笔记有关，先基于笔记作答，不要忽略笔记上下文。"
    )

    # 核心提示词拼装：把“当前笔记全文”强制注入上下文，确保模型回答紧扣正文内容。
    composed_messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "system",
            "content": f"当前笔记全文如下：\n{payload.current_note_content}",
        },
    ]
    for msg in payload.messages:
        composed_messages.append(
            {
                "role": msg.role,
                "content": msg.content,
            }
        )

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            stream = await client.chat.completions.create(
                model=model_name,
                messages=composed_messages,
                stream=True,
                temperature=0.7,
            )
            # 核心流式逻辑：每拿到一个 token 就立刻推送给前端，实现“打字机”效果。
            async for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    yield sse_event({"type": "token", "content": delta})
            yield sse_event({"type": "done"})
        except Exception as error:
            yield sse_event({"type": "error", "content": str(error)})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )
