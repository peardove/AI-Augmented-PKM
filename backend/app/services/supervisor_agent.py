"""
超管模式：工作区 JSON 上下文 + OpenAI Tool 调度的具体执行逻辑。
"""
import json
from typing import Any

from sqlalchemy import desc, select

from ..db import Note, NoteFolder, NoteChatSession, SupervisorAction
from .naming import allocate_unique_note_title, note_title_exists
from .note_links import sync_note_links
from .note_order import next_note_order, normalize_folder_note_order

SUPERVISOR_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "create_folder",
            "description": "创建文件夹。若已存在同名文件夹则复用其 folder_id。",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "文件夹名"},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_note",
            "description": "在指定 folder_id 下创建笔记。folder_id 为 null 表示未分类。标题冲突时自动加后缀。",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "content": {"type": "string"},
                    "folder_id": {"type": ["integer", "null"]},
                },
                "required": ["title", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "move_note",
            "description": "将笔记移动到其他文件夹。目标栏若已有同名笔记，会自动在标题后加 1/2/… 后缀。",
            "parameters": {
                "type": "object",
                "properties": {
                    "note_id": {"type": "integer"},
                    "target_folder_id": {"type": ["integer", "null"]},
                },
                "required": ["note_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_note_edit",
            "description": "提议修改某篇笔记全文。不会立即落库，用户确认后才写入。",
            "parameters": {
                "type": "object",
                "properties": {
                    "note_id": {"type": "integer"},
                    "new_content": {"type": "string"},
                },
                "required": ["note_id", "new_content"],
            },
        },
    },
]


async def build_workspace_context(session, user_id: int) -> str:
    """供 system prompt 使用：folder 列表 + 最近更新 500 条笔记的 id/title/folder_id。"""
    f_result = await session.execute(
        select(NoteFolder).where(NoteFolder.user_id == user_id).order_by(NoteFolder.folder_id.asc())
    )
    folders = f_result.scalars().all()
    n_result = await session.execute(
        select(Note)
        .where(Note.user_id == user_id)
        .order_by(desc(Note.updated_at), desc(Note.note_id))
        .limit(500)
    )
    notes = n_result.scalars().all()
    payload = {
        "folders": [{"folder_id": f.folder_id, "name": f.folder_name} for f in folders],
        "notes": [
            {"note_id": n.note_id, "title": n.title, "folder_id": n.folder_id} for n in notes
        ],
    }
    return json.dumps(payload, ensure_ascii=False)


async def _get_note_for_user(session, user_id: int, note_id: int) -> Note | None:
    r = await session.execute(select(Note).where(Note.note_id == note_id, Note.user_id == user_id))
    return r.scalar_one_or_none()


async def _get_folder_for_user(session, user_id: int, folder_id: int) -> NoteFolder | None:
    r = await session.execute(
        select(NoteFolder).where(NoteFolder.folder_id == folder_id, NoteFolder.user_id == user_id)
    )
    return r.scalar_one_or_none()


async def run_tool(
    session,
    user_id: int,
    sup_session_id: int,
    name: str,
    arguments: dict,
) -> dict:
    if name == "create_folder":
        raw = str(arguments.get("name") or "").strip() or "未命名文件夹"
        if len(raw) > 60:
            raw = raw[:60]
        r = await session.execute(
            select(NoteFolder).where(NoteFolder.user_id == user_id, NoteFolder.folder_name == raw)
        )
        existing = r.scalars().first()
        if existing is not None:
            await _log_action(
                session,
                user_id,
                sup_session_id,
                "create_folder",
                "folder",
                existing.folder_id,
                existing.folder_name,
                json.dumps({"existed": True}, ensure_ascii=False),
                "skipped",
            )
            return {"ok": True, "folder_id": existing.folder_id, "folder_name": existing.folder_name, "existed": True}
        folder = NoteFolder(user_id=user_id, folder_name=raw)
        session.add(folder)
        await session.flush()
        await _log_action(
            session,
            user_id,
            sup_session_id,
            "create_folder",
            "folder",
            folder.folder_id,
            folder.folder_name,
            json.dumps({"existed": False}, ensure_ascii=False),
            "ok",
        )
        return {
            "ok": True,
            "folder_id": folder.folder_id,
            "folder_name": folder.folder_name,
            "existed": False,
        }

    if name == "create_note":
        title = str(arguments.get("title") or "").strip() or "未命名笔记"
        content = str(arguments.get("content") or "")
        folder_id = arguments.get("folder_id")
        if folder_id is not None:
            folder_id = int(folder_id)
            fol = await _get_folder_for_user(session, user_id, folder_id)
            if fol is None:
                return {"ok": False, "error": f"folder_id 不存在: {folder_id}"}
        else:
            folder_id = None
        if title == "未命名笔记":
            final_title = await allocate_unique_note_title(session, user_id, folder_id, "未命名笔记")
        else:
            if await note_title_exists(session, user_id, folder_id, title):
                final_title = await allocate_unique_note_title(session, user_id, folder_id, title)
            else:
                final_title = title
        note = Note(
            user_id=user_id,
            title=final_title,
            content_md=content,
            folder_id=folder_id,
            note_order=await next_note_order(session, user_id, folder_id),
        )
        session.add(note)
        await session.flush()
        await sync_note_links(session, note.note_id, user_id, note.content_md)
        await _log_action(
            session,
            user_id,
            sup_session_id,
            "create_note",
            "note",
            note.note_id,
            note.title,
            json.dumps({"title_requested": title, "title_final": final_title}, ensure_ascii=False),
            "ok",
        )
        return {
            "ok": True,
            "note_id": note.note_id,
            "title": note.title,
            "folder_id": note.folder_id,
        }

    if name == "move_note":
        note_id = int(arguments.get("note_id", 0))
        target = arguments.get("target_folder_id")
        target_folder_id = None if target is None else int(target)
        note = await _get_note_for_user(session, user_id, note_id)
        if note is None:
            return {"ok": False, "error": f"note_id 不存在: {note_id}"}
        if target_folder_id is not None:
            fol = await _get_folder_for_user(session, user_id, target_folder_id)
            if fol is None:
                return {"ok": False, "error": f"target_folder_id 不存在: {target_folder_id}"}
        old_folder_id = note.folder_id
        if note.folder_id != target_folder_id:
            note.title = await allocate_unique_note_title(
                session, user_id, target_folder_id, note.title, exclude_note_id=note.note_id
            )
            note.folder_id = target_folder_id
            note.note_order = await next_note_order(session, user_id, target_folder_id)
            await normalize_folder_note_order(session, user_id, old_folder_id)
        await _log_action(
            session,
            user_id,
            sup_session_id,
            "move_note",
            "note",
            note.note_id,
            note.title,
            json.dumps({"old_folder_id": old_folder_id, "target_folder_id": target_folder_id}, ensure_ascii=False),
            "ok",
        )
        return {
            "ok": True,
            "note_id": note.note_id,
            "title": note.title,
            "folder_id": note.folder_id,
        }

    if name == "propose_note_edit":
        note_id = int(arguments.get("note_id", 0))
        new_content = str(arguments.get("new_content") or "")
        note = await _get_note_for_user(session, user_id, note_id)
        if note is None:
            return {"ok": False, "error": f"note_id 不存在: {note_id}"}
        old_content = note.content_md or ""
        sa = SupervisorAction(
            user_id=user_id,
            session_id=sup_session_id,
            action_type="modify_note",
            target_kind="note",
            target_id=note_id,
            target_name=note.title,
            payload_json=json.dumps(
                {"old_content": old_content, "new_content": new_content},
                ensure_ascii=False,
            ),
            status="pending_confirm",
        )
        session.add(sa)
        await session.flush()
        return {
            "ok": True,
            "status": "pending_confirm",
            "action_id": sa.action_id,
            "note_id": note_id,
            "message": "已生成修改建议，请用户在界面确认后落库。",
        }

    return {"ok": False, "error": f"未知工具: {name}"}


async def _log_action(
    session,
    user_id: int,
    sup_session_id: int,
    action_type: str,
    target_kind: str,
    target_id: int | None,
    target_name: str,
    payload: str,
    status: str,
) -> None:
    sa = SupervisorAction(
        user_id=user_id,
        session_id=sup_session_id,
        action_type=action_type,
        target_kind=target_kind,
        target_id=target_id,
        target_name=target_name or "",
        payload_json=payload,
        status=status,
    )
    session.add(sa)
