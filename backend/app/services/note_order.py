"""
笔记排序工具：获取下一个 note_order 值，以及规范化文件夹内笔记排序。
"""
from sqlalchemy import func, select

from ..db import Note


async def next_note_order(session, user_id: int, folder_id: int | None) -> int:
    query = select(func.max(Note.note_order)).where(Note.user_id == user_id)
    if folder_id is None:
        query = query.where(Note.folder_id.is_(None))
    else:
        query = query.where(Note.folder_id == folder_id)
    result = await session.execute(query)
    max_order = result.scalar_one_or_none()
    return int(max_order or 0) + 10


async def normalize_folder_note_order(session, user_id: int, folder_id: int | None) -> None:
    query = select(Note).where(Note.user_id == user_id)
    if folder_id is None:
        query = query.where(Note.folder_id.is_(None))
    else:
        query = query.where(Note.folder_id == folder_id)
    query = query.order_by(Note.note_order.asc(), Note.updated_at.desc(), Note.note_id.asc())
    result = await session.execute(query)
    notes = result.scalars().all()
    for index, note in enumerate(notes):
        note.note_order = (index + 1) * 10
