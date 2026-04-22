"""超管模式：会话管理、流式对话（OpenAI tools）、修改确认。"""
import json
from typing import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, desc, func, select, update

from ..core.config import LLM_MODEL
from ..core.database import session_maker
from ..core.deps import get_current_user
from ..db import Note, NoteChatMessage, NoteChatSession, SupervisorAction, User
from ..models.schemas import ChatSessionMessagesUpdateRequest, ChatSessionRenameRequest, SupervisorChatRequest
from ..services.llm import build_openai_client, sse_event
from ..services.note_links import sync_note_links
from ..services.supervisor_agent import SUPERVISOR_TOOLS, build_workspace_context, run_tool

router = APIRouter()

SYSTEM_PROMPT = """你是知识库「超管」智能体。用户可通过自然语言指令管理其笔记与文件夹。
你必须严格使用工具参数中的 note_id、folder_id（来自工作区 JSON），禁止仅凭标题猜测目标。
禁止删除任何数据；用户要求删除时请说明需用户手动删除。
文件操作说明：
- create_folder：创建文件夹；同名已存在则复用（工具会返回 existed）。
- create_note：在指定 folder_id 下创建笔记；folder_id 为 null 表示未分类。
- move_note：移动笔记到目标文件夹。
- propose_note_edit：提议修改笔记全文，需用户确认后才生效；不要自行假设已写入。"""


def _assistant_message_to_dict(msg) -> dict:
    d: dict = {"role": "assistant", "content": msg.content or ""}
    if msg.tool_calls:
        d["tool_calls"] = [
            {
                "id": tc.id,
                "type": "function",
                "function": {"name": tc.function.name, "arguments": tc.function.arguments or "{}"},
            }
            for tc in msg.tool_calls
        ]
    return d


@router.get("/api/supervisor/sessions")
async def list_supervisor_sessions(current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        result = await session.execute(
            select(NoteChatSession)
            .where(
                NoteChatSession.user_id == current_user.user_id,
                NoteChatSession.scope == "supervisor",
            )
            .order_by(desc(NoteChatSession.updated_at))
        )
        rows = result.scalars().all()
        return [
            {
                "session_id": r.session_id,
                "session_title": r.session_title,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ]


@router.post("/api/supervisor/sessions")
async def create_supervisor_session(current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        chat = NoteChatSession(
            note_id=None,
            user_id=current_user.user_id,
            session_title="超管会话",
            assistant_mode="supervisor",
            scene_mode="study",
            scope="supervisor",
        )
        session.add(chat)
        await session.commit()
        await session.refresh(chat)
        return {
            "session_id": chat.session_id,
            "session_title": chat.session_title,
            "updated_at": chat.updated_at.isoformat() if chat.updated_at else None,
        }


@router.put("/api/supervisor/sessions/{session_id}")
async def rename_supervisor_session(
    session_id: int, payload: ChatSessionRenameRequest, current_user: User = Depends(get_current_user)
):
    async with session_maker() as session:
        result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == current_user.user_id,
                NoteChatSession.scope == "supervisor",
            )
        )
        row = result.scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="会话不存在")
        row.session_title = payload.session_title.strip() or "超管会话"
        row.updated_at = func.now()
        await session.commit()
        await session.refresh(row)
        return {
            "session_id": row.session_id,
            "session_title": row.session_title,
            "updated_at": row.updated_at.isoformat() if row.updated_at else None,
        }


@router.delete("/api/supervisor/sessions/{session_id}")
async def delete_supervisor_session(session_id: int, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == current_user.user_id,
                NoteChatSession.scope == "supervisor",
            )
        )
        row = result.scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="会话不存在")
        await session.execute(delete(SupervisorAction).where(SupervisorAction.session_id == session_id))
        await session.delete(row)
        await session.commit()
        return {"ok": True}


@router.get("/api/supervisor/actions")
async def list_supervisor_actions(session_id: int, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        s_result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == current_user.user_id,
                NoteChatSession.scope == "supervisor",
            )
        )
        if s_result.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="会话不存在")
        a_result = await session.execute(
            select(SupervisorAction)
            .where(SupervisorAction.session_id == session_id, SupervisorAction.user_id == current_user.user_id)
            .order_by(SupervisorAction.action_id.desc())
        )
        actions = a_result.scalars().all()
        return [
            {
                "action_id": a.action_id,
                "action_type": a.action_type,
                "target_kind": a.target_kind,
                "target_id": a.target_id,
                "target_name": a.target_name,
                "status": a.status,
                "payload": json.loads(a.payload_json) if a.payload_json else {},
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in actions
        ]


@router.get("/api/supervisor/messages/{session_id}")
async def get_supervisor_messages(session_id: int, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        s_result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == current_user.user_id,
                NoteChatSession.scope == "supervisor",
            )
        )
        if s_result.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="会话不存在")
        m_result = await session.execute(
            select(NoteChatMessage)
            .where(NoteChatMessage.session_id == session_id)
            .order_by(NoteChatMessage.created_at.asc())
        )
        items = m_result.scalars().all()
        return {
            "session_id": session_id,
            "messages": [{"role": m.role, "content": m.content} for m in items],
        }


@router.put("/api/supervisor/sessions/{session_id}/messages")
async def save_supervisor_messages(
    session_id: int, payload: ChatSessionMessagesUpdateRequest, current_user: User = Depends(get_current_user)
):
    async with session_maker() as session:
        s_result = await session.execute(
            select(NoteChatSession).where(
                NoteChatSession.session_id == session_id,
                NoteChatSession.user_id == current_user.user_id,
                NoteChatSession.scope == "supervisor",
            )
        )
        chat_session = s_result.scalar_one_or_none()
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


@router.post("/api/supervisor/modify/{action_id}/confirm")
async def confirm_modify(action_id: int, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        result = await session.execute(
            select(SupervisorAction).where(
                SupervisorAction.action_id == action_id,
                SupervisorAction.user_id == current_user.user_id,
                SupervisorAction.action_type == "modify_note",
                SupervisorAction.status == "pending_confirm",
            )
        )
        act = result.scalar_one_or_none()
        if act is None:
            raise HTTPException(status_code=404, detail="待确认操作不存在")
        data = json.loads(act.payload_json or "{}")
        new_content = data.get("new_content", "")
        note_result = await session.execute(
            select(Note).where(Note.note_id == act.target_id, Note.user_id == current_user.user_id)
        )
        note = note_result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")
        note.content_md = str(new_content)
        await sync_note_links(session, note.note_id, current_user.user_id, note.content_md)
        act.status = "confirmed"
        act.payload_json = json.dumps({**data, "applied": True}, ensure_ascii=False)
        await session.commit()
        return {"ok": True, "note_id": note.note_id}


@router.post("/api/supervisor/modify/{action_id}/reject")
async def reject_modify(action_id: int, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        result = await session.execute(
            select(SupervisorAction).where(
                SupervisorAction.action_id == action_id,
                SupervisorAction.user_id == current_user.user_id,
                SupervisorAction.status == "pending_confirm",
            )
        )
        act = result.scalar_one_or_none()
        if act is None:
            raise HTTPException(status_code=404, detail="待确认操作不存在")
        act.status = "rejected"
        await session.commit()
        return {"ok": True}


@router.post("/api/supervisor/chat")
async def supervisor_chat(payload: SupervisorChatRequest, current_user: User = Depends(get_current_user)):
    client = build_openai_client()
    sup_id = payload.session_id

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            async with session_maker() as session:
                s_result = await session.execute(
                    select(NoteChatSession).where(
                        NoteChatSession.session_id == sup_id,
                        NoteChatSession.user_id == current_user.user_id,
                        NoteChatSession.scope == "supervisor",
                    )
                )
                chat_row = s_result.scalar_one_or_none()
                if chat_row is None:
                    yield sse_event({"type": "error", "content": "超管会话不存在"})
                    yield sse_event({"type": "done"})
                    return

                workspace = await build_workspace_context(session, current_user.user_id)
                messages: list[dict] = [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "system",
                        "content": "当前工作区 JSON（含 folder_id 与 note_id，操作必须引用此数据）：\n" + workspace,
                    },
                ]
                for m in payload.messages:
                    messages.append({"role": m.role, "content": m.content})

                for _ in range(12):
                    resp = await client.chat.completions.create(
                        model=LLM_MODEL,
                        messages=messages,
                        tools=SUPERVISOR_TOOLS,
                        tool_choice="auto",
                        temperature=0.35,
                    )
                    msg = resp.choices[0].message
                    if msg.tool_calls:
                        messages.append(_assistant_message_to_dict(msg))
                        for tc in msg.tool_calls:
                            name = tc.function.name
                            try:
                                args = json.loads(tc.function.arguments or "{}")
                            except json.JSONDecodeError:
                                args = {}
                            t_result = await run_tool(
                                session,
                                current_user.user_id,
                                sup_id,
                                name,
                                args,
                            )
                            await session.commit()
                            yield sse_event({"type": "tool_result", "name": name, "result": t_result})
                            messages.append(
                                {
                                    "role": "tool",
                                    "tool_call_id": tc.id,
                                    "content": json.dumps(t_result, ensure_ascii=False),
                                }
                            )
                        continue

                    text = (msg.content or "").strip() or "已完成。"
                    yield sse_event({"type": "token", "content": text})
                    await session.execute(
                        update(NoteChatSession)
                        .where(NoteChatSession.session_id == sup_id)
                        .values(updated_at=func.now())
                    )
                    await session.commit()
                    break
                else:
                    yield sse_event({"type": "error", "content": "工具轮次过多，已中止。"})

            yield sse_event({"type": "done"})
        except Exception as error:
            yield sse_event({"type": "error", "content": str(error)})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )
