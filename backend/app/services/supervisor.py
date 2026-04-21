"""
Supervisor 模式下的知识库操作执行器：
支持创建文件夹、创建笔记、写入笔记、移动笔记。
"""
from sqlalchemy import desc, select

from ..db import Note, NoteFolder
from .note_links import sync_note_links
from .note_order import next_note_order, normalize_folder_note_order


async def find_note_by_title(session, user_id: int, note_title: str) -> Note | None:
    title = (note_title or "").strip()
    if not title:
        return None
    result = await session.execute(
        select(Note)
        .where(
            Note.user_id == user_id,
            Note.title == title,
        )
        .order_by(desc(Note.updated_at), desc(Note.note_id))
    )
    return result.scalars().first()


async def find_or_create_folder(session, user_id: int, folder_name: str) -> NoteFolder:
    clean_name = (folder_name or "").strip() or "未命名文件夹"
    result = await session.execute(
        select(NoteFolder)
        .where(
            NoteFolder.user_id == user_id,
            NoteFolder.folder_name == clean_name,
        )
        .order_by(NoteFolder.folder_id.asc())
    )
    folder = result.scalars().first()
    if folder is not None:
        return folder
    folder = NoteFolder(user_id=user_id, folder_name=clean_name)
    session.add(folder)
    await session.flush()
    return folder


async def execute_supervisor_operations(
    operations: list[dict],
    user_id: int,
    session_maker,
) -> list[dict]:
    """
    执行 Supervisor 模式下的批量操作。
    session_maker 由调用方（路由层）传入，避免循环导入。
    """
    results: list[dict] = []
    if not operations:
        return results

    async with session_maker() as session:
        for idx, op in enumerate(operations):
            op_type = str(op.get("type") or "").strip().lower()
            if not op_type:
                results.append({"index": idx, "status": "skipped", "reason": "缺少 type 字段"})
                continue

            normalized_type = {
                "create_file": "create_note",
                "write_file": "write_note",
                "move_file": "move_note",
            }.get(op_type, op_type)

            try:
                if normalized_type == "create_folder":
                    folder_name = str(op.get("folder_name") or "").strip() or "未命名文件夹"
                    if len(folder_name) > 60:
                        folder_name = folder_name[:60]
                    folder = await find_or_create_folder(session, user_id, folder_name)
                    results.append(
                        {
                            "index": idx,
                            "type": normalized_type,
                            "status": "ok",
                            "folder_id": folder.folder_id,
                            "folder_name": folder.folder_name,
                        }
                    )
                    continue

                if normalized_type == "create_note":
                    title = str(op.get("title") or "").strip() or "未命名笔记"
                    content_md = str(op.get("content") or "")
                    folder_name = str(op.get("folder_name") or "").strip()
                    folder_id = None
                    if folder_name:
                        folder = await find_or_create_folder(session, user_id, folder_name)
                        folder_id = folder.folder_id
                    existed = await find_note_by_title(session, user_id, title)
                    if existed is not None:
                        results.append(
                            {
                                "index": idx,
                                "type": normalized_type,
                                "status": "skipped",
                                "reason": f"同名笔记已存在：{title}",
                                "note_id": existed.note_id,
                            }
                        )
                        continue
                    note = Note(
                        user_id=user_id,
                        title=title,
                        content_md=content_md,
                        folder_id=folder_id,
                        note_order=await next_note_order(session, user_id, folder_id),
                    )
                    session.add(note)
                    await session.flush()
                    await sync_note_links(session, note.note_id, user_id, note.content_md)
                    results.append(
                        {
                            "index": idx,
                            "type": normalized_type,
                            "status": "ok",
                            "note_id": note.note_id,
                            "title": note.title,
                            "folder_id": note.folder_id,
                        }
                    )
                    continue

                if normalized_type == "write_note":
                    note_title = str(op.get("note_title") or "").strip()
                    note = await find_note_by_title(session, user_id, note_title)
                    if note is None:
                        results.append(
                            {
                                "index": idx,
                                "type": normalized_type,
                                "status": "skipped",
                                "reason": f"未找到笔记：{note_title or '未命名'}",
                            }
                        )
                        continue
                    content = str(op.get("content") or "")
                    write_mode = str(op.get("mode") or "replace").strip().lower()
                    if write_mode == "append":
                        prefix = "\n\n" if (note.content_md or "").strip() else ""
                        note.content_md = f"{note.content_md or ''}{prefix}{content}"
                    else:
                        note.content_md = content
                    await sync_note_links(session, note.note_id, user_id, note.content_md)
                    results.append(
                        {
                            "index": idx,
                            "type": normalized_type,
                            "status": "ok",
                            "note_id": note.note_id,
                            "title": note.title,
                            "mode": "append" if write_mode == "append" else "replace",
                        }
                    )
                    continue

                if normalized_type == "move_note":
                    note_title = str(op.get("note_title") or "").strip()
                    note = await find_note_by_title(session, user_id, note_title)
                    if note is None:
                        results.append(
                            {
                                "index": idx,
                                "type": normalized_type,
                                "status": "skipped",
                                "reason": f"未找到笔记：{note_title or '未命名'}",
                            }
                        )
                        continue
                    target_folder_name = str(op.get("target_folder_name") or "").strip()
                    target_folder_id = None
                    if target_folder_name:
                        folder = await find_or_create_folder(session, user_id, target_folder_name)
                        target_folder_id = folder.folder_id
                    old_folder_id = note.folder_id
                    note.folder_id = target_folder_id
                    note.note_order = await next_note_order(session, user_id, target_folder_id)
                    await normalize_folder_note_order(session, user_id, old_folder_id)
                    results.append(
                        {
                            "index": idx,
                            "type": normalized_type,
                            "status": "ok",
                            "note_id": note.note_id,
                            "title": note.title,
                            "target_folder_id": note.folder_id,
                            "target_folder_name": target_folder_name or "未分类",
                        }
                    )
                    continue

                results.append(
                    {
                        "index": idx,
                        "type": normalized_type,
                        "status": "skipped",
                        "reason": f"不支持的操作类型：{op_type}",
                    }
                )
            except Exception as op_error:
                results.append(
                    {
                        "index": idx,
                        "type": normalized_type,
                        "status": "error",
                        "reason": str(op_error),
                    }
                )

        await session.commit()
    return results
