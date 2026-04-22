"""聊天会话路由：/api/notes/{id}/chat-sessions、/api/chat-sessions/*、旧版 chat-history"""
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, func, select

from ..core.config import LLM_MODEL
from ..core.database import session_maker
from ..core.deps import get_current_user
from ..db import Note, NoteChatMessage, NoteChatSession, User
from ..models.schemas import (
    ChatHistoryRequest,
    ChatSessionAutoTitleRequest,
    ChatSessionCreateRequest,
    ChatSessionMessagesUpdateRequest,
    ChatSessionRenameRequest,
)
from ..services.llm import build_openai_client

router = APIRouter()


@router.get("/api/chat-sessions/search")
async def search_all_chat_sessions(q: str = "", current_user: User = Depends(get_current_user)):
    keyword = (q or "").strip()
    if not keyword:
        return {"sessions": []}
    pattern = f"%{keyword}%"
    async with session_maker() as session:
        m_res = await session.execute(
            select(NoteChatMessage.session_id)
            .join(NoteChatSession, NoteChatMessage.session_id == NoteChatSession.session_id)
            .where(NoteChatSession.user_id == current_user.user_id, NoteChatMessage.content.like(pattern))
        )
        from_msg = {int(r.session_id) for r in m_res.all()}
        t_res = await session.execute(
            select(NoteChatSession.session_id).where(
                NoteChatSession.user_id == current_user.user_id,
                NoteChatSession.session_title.like(pattern),
            )
        )
        from_title = {int(r.session_id) for r in t_res.all()}
        all_ids = from_msg | from_title
        if not all_ids:
            return {"sessions": []}
        result = await session.execute(
            select(NoteChatSession)
            .where(NoteChatSession.session_id.in_(all_ids), NoteChatSession.user_id == current_user.user_id)
            .order_by(desc(NoteChatSession.updated_at))
            .limit(200)
        )
        rows = result.scalars().all()
        return {
            "sessions": [
                {
                    "session_id": r.session_id,
                    "session_title": r.session_title,
                    "note_id": r.note_id,
                    "scope": getattr(r, "scope", None) or "note",
                    "updated_at": r.updated_at.isoformat() if r.updated_at else None,
                }
                for r in rows
            ]
        }


@router.get("/api/notes/{note_id}/chat-sessions")
async def get_chat_sessions(note_id: int, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        note_result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == current_user.user_id)
        )
        note = note_result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")

        result = await session.execute(
            select(NoteChatSession)
            .where(NoteChatSession.note_id == note_id, NoteChatSession.user_id == current_user.user_id)
            .order_by(desc(NoteChatSession.updated_at))
        )
        sessions = result.scalars().all()
        return [
            {
                "session_id": item.session_id,
                "session_title": item.session_title,
                "assistant_mode": item.assistant_mode or "dialogue",
                "scene_mode": item.scene_mode or "study",
                "updated_at": item.updated_at.isoformat() if item.updated_at else None,
            }
            for item in sessions
        ]


@router.post("/api/notes/{note_id}/chat-sessions")
async def create_chat_session(
    note_id: int, payload: ChatSessionCreateRequest, current_user: User = Depends(get_current_user)
):
    async with session_maker() as session:
        note_result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == current_user.user_id)
        )
        note = note_result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")

        chat_session = NoteChatSession(
            note_id=note_id,
            user_id=current_user.user_id,
            session_title=payload.session_title.strip() or "新会话",
            assistant_mode=(payload.assistant_mode or "dialogue").strip().lower(),
            scene_mode=(payload.scene_mode or "study").strip().lower(),
            scope="note",
        )
        session.add(chat_session)
        await session.commit()
        await session.refresh(chat_session)
        return {
            "session_id": chat_session.session_id,
            "session_title": chat_session.session_title,
            "assistant_mode": chat_session.assistant_mode or "dialogue",
            "scene_mode": chat_session.scene_mode or "study",
            "updated_at": chat_session.updated_at.isoformat() if chat_session.updated_at else None,
        }


@router.put("/api/chat-sessions/{session_id}")
async def rename_chat_session(
    session_id: int, payload: ChatSessionRenameRequest, current_user: User = Depends(get_current_user)
):
    async with session_maker() as session:
        result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == current_user.user_id,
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
            "assistant_mode": chat_session.assistant_mode or "dialogue",
            "scene_mode": chat_session.scene_mode or "study",
            "updated_at": chat_session.updated_at.isoformat() if chat_session.updated_at else None,
        }


@router.delete("/api/chat-sessions/{session_id}")
async def delete_chat_session(session_id: int, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == current_user.user_id,
            )
        )
        chat_session = result.scalar_one_or_none()
        if chat_session is None:
            raise HTTPException(status_code=404, detail="会话不存在")
        await session.delete(chat_session)
        await session.commit()
        return {"ok": True}


@router.post("/api/chat-sessions/{session_id}/auto-title")
async def auto_title_chat_session(
    session_id: int, payload: ChatSessionAutoTitleRequest, current_user: User = Depends(get_current_user)
):
    async with session_maker() as session:
        result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == current_user.user_id,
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
        compact_messages = payload.messages[-8:] if payload.messages else []
        messages_text = "\n".join([f"{item.role}: {item.content}" for item in compact_messages])

        response = await client.chat.completions.create(
            model=LLM_MODEL,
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


@router.get("/api/chat-sessions/{session_id}/messages")
async def get_chat_session_messages(session_id: int, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        session_result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == current_user.user_id,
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
            "messages": [{"role": item.role, "content": item.content} for item in messages],
        }


@router.put("/api/chat-sessions/{session_id}/messages")
async def update_chat_session_messages(
    session_id: int, payload: ChatSessionMessagesUpdateRequest, current_user: User = Depends(get_current_user)
):
    async with session_maker() as session:
        session_result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == current_user.user_id,
            )
        )
        chat_session = session_result.scalar_one_or_none()
        if chat_session is None:
            raise HTTPException(status_code=404, detail="会话不存在")

        await session.execute(
            NoteChatMessage.__table__.delete().where(NoteChatMessage.session_id == session_id)
        )
        for msg in payload.messages:
            session.add(NoteChatMessage(session_id=session_id, role=msg.role, content=msg.content))

        chat_session.updated_at = func.now()
        await session.commit()
        return {"ok": True}


@router.get("/api/notes/{note_id}/chat-history")
async def get_note_chat_history(note_id: int, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == current_user.user_id)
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


@router.put("/api/notes/{note_id}/chat-history")
async def update_note_chat_history(
    note_id: int, payload: ChatHistoryRequest, current_user: User = Depends(get_current_user)
):
    async with session_maker() as session:
        result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == current_user.user_id)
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
