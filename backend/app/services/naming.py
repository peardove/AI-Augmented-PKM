"""
笔记/文件夹命名：同级唯一、自动加后缀（移动时）、未命名笔记链式编号。
"""
from sqlalchemy import select

from ..db import Note, NoteFolder


async def note_title_exists(
    session,
    user_id: int,
    folder_id: int | None,
    title: str,
    exclude_note_id: int | None = None,
) -> bool:
    q = select(Note.note_id).where(Note.user_id == user_id, Note.title == title)
    if folder_id is None:
        q = q.where(Note.folder_id.is_(None))
    else:
        q = q.where(Note.folder_id == folder_id)
    if exclude_note_id is not None:
        q = q.where(Note.note_id != exclude_note_id)
    r = await session.execute(q.limit(1))
    return r.scalar_one_or_none() is not None


async def allocate_unique_note_title(
    session,
    user_id: int,
    folder_id: int | None,
    desired_title: str,
    exclude_note_id: int | None = None,
) -> str:
    """
    若 desired_title 可用则原样返回；否则依次尝试「标题 1」「标题 2」… 直到唯一。
    """
    base = (desired_title or "").strip() or "未命名笔记"
    if not await note_title_exists(session, user_id, folder_id, base, exclude_note_id):
        return base
    n = 1
    while True:
        candidate = f"{base} {n}"
        if not await note_title_exists(session, user_id, folder_id, candidate, exclude_note_id):
            return candidate
        n += 1
        if n > 10000:
            raise RuntimeError("allocate_unique_note_title: 无法分配唯一标题")


async def folder_name_exists(
    session,
    user_id: int,
    folder_name: str,
    exclude_folder_id: int | None = None,
) -> bool:
    q = select(NoteFolder.folder_id).where(
        NoteFolder.user_id == user_id,
        NoteFolder.folder_name == folder_name,
    )
    if exclude_folder_id is not None:
        q = q.where(NoteFolder.folder_id != exclude_folder_id)
    r = await session.execute(q.limit(1))
    return r.scalar_one_or_none() is not None
