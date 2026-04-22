"""笔记 CRUD、搜索、排序、双链、图谱路由"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, desc, func, or_, select

from ..core.database import session_maker
from ..core.deps import get_current_user
from ..db import Note, NoteFolder, NoteLink, User
from ..models.schemas import NoteCreateRequest, NoteReorderRequest, NoteUpdateRequest
from ..services.naming import allocate_unique_note_title, note_title_exists
from ..services.note_links import sync_note_links
from ..services.note_order import next_note_order, normalize_folder_note_order

router = APIRouter()


@router.get("/api/notes")
async def get_notes(current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        result = await session.execute(
            select(Note)
            .where(Note.user_id == current_user.user_id)
            .order_by(Note.folder_id.asc(), Note.note_order.asc(), desc(Note.updated_at), Note.note_id.asc())
        )
        notes = result.scalars().all()
        return [
            {
                "note_id": note.note_id,
                "title": note.title,
                "folder_id": note.folder_id,
                "note_order": note.note_order,
                "updated_at": note.updated_at.isoformat() if note.updated_at else None,
            }
            for note in notes
        ]


@router.get("/api/notes/search")
async def search_notes(q: str = "", current_user: User = Depends(get_current_user)):
    keyword = (q or "").strip()
    if not keyword:
        return {"note_ids": []}
    pattern = f"%{keyword}%"
    async with session_maker() as session:
        result = await session.execute(
            select(Note.note_id)
            .where(
                Note.user_id == current_user.user_id,
                or_(
                    Note.title.like(pattern),
                    Note.content_md.like(pattern),
                ),
            )
            .order_by(desc(Note.updated_at), Note.note_id.desc())
            .limit(500)
        )
        return {"note_ids": [int(row.note_id) for row in result.all()]}


@router.post("/api/notes")
async def create_note(payload: NoteCreateRequest, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        folder_id = payload.folder_id
        if folder_id is not None:
            folder_result = await session.execute(
                select(NoteFolder).where(
                    NoteFolder.folder_id == folder_id,
                    NoteFolder.user_id == current_user.user_id,
                )
            )
            folder = folder_result.scalar_one_or_none()
            if folder is None:
                raise HTTPException(status_code=404, detail="文件夹不存在")
        raw_title = payload.title.strip() or "未命名笔记"
        if raw_title == "未命名笔记":
            title = await allocate_unique_note_title(
                session, current_user.user_id, folder_id, "未命名笔记", exclude_note_id=None
            )
        else:
            if await note_title_exists(session, current_user.user_id, folder_id, raw_title):
                raise HTTPException(status_code=409, detail="已存在同名笔记，请使用其他标题")
            title = raw_title
        note = Note(
            user_id=current_user.user_id,
            title=title,
            content_md=payload.content_md,
            folder_id=folder_id,
            note_order=await next_note_order(session, current_user.user_id, folder_id),
        )
        session.add(note)
        await session.commit()
        await session.refresh(note)
        await sync_note_links(session, note.note_id, current_user.user_id, note.content_md)
        await session.commit()
        return {
            "note_id": note.note_id,
            "title": note.title,
            "content_md": note.content_md,
            "folder_id": note.folder_id,
            "note_order": note.note_order,
            "updated_at": note.updated_at.isoformat() if note.updated_at else None,
        }


@router.get("/api/notes/{note_id}")
async def get_note(note_id: int, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == current_user.user_id)
        )
        note = result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")
        return {
            "note_id": note.note_id,
            "title": note.title,
            "content_md": note.content_md,
            "folder_id": note.folder_id,
            "note_order": note.note_order,
            "updated_at": note.updated_at.isoformat() if note.updated_at else None,
        }


@router.put("/api/notes/{note_id}")
async def update_note(note_id: int, payload: NoteUpdateRequest, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == current_user.user_id)
        )
        note = result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")

        new_title = payload.title.strip() or "未命名笔记"
        note.content_md = payload.content_md
        if payload.folder_id is not None:
            folder_result = await session.execute(
                select(NoteFolder).where(
                    NoteFolder.folder_id == payload.folder_id,
                    NoteFolder.user_id == current_user.user_id,
                )
            )
            folder = folder_result.scalar_one_or_none()
            if folder is None:
                raise HTTPException(status_code=404, detail="文件夹不存在")
            target_folder_id = payload.folder_id
        else:
            target_folder_id = None

        if note.folder_id != target_folder_id:
            final_title = await allocate_unique_note_title(
                session, current_user.user_id, target_folder_id, new_title, exclude_note_id=note.note_id
            )
            note.title = final_title
            if payload.folder_id is not None:
                old_folder_id = note.folder_id
                note.folder_id = payload.folder_id
                note.note_order = await next_note_order(session, current_user.user_id, payload.folder_id)
                await normalize_folder_note_order(session, current_user.user_id, old_folder_id)
            else:
                if note.folder_id is not None:
                    old_folder_id = note.folder_id
                    note.folder_id = None
                    note.note_order = await next_note_order(session, current_user.user_id, None)
                    await normalize_folder_note_order(session, current_user.user_id, old_folder_id)
        else:
            if new_title != note.title:
                if new_title == "未命名笔记":
                    note.title = await allocate_unique_note_title(
                        session, current_user.user_id, note.folder_id, "未命名笔记", exclude_note_id=note.note_id
                    )
                else:
                    if await note_title_exists(
                        session,
                        current_user.user_id,
                        note.folder_id,
                        new_title,
                        exclude_note_id=note.note_id,
                    ):
                        raise HTTPException(status_code=409, detail="已存在同名笔记，请使用其他标题")
                    note.title = new_title
            else:
                note.title = new_title
        await sync_note_links(session, note.note_id, current_user.user_id, note.content_md)
        await session.commit()
        await session.refresh(note)
        return {
            "note_id": note.note_id,
            "title": note.title,
            "content_md": note.content_md,
            "folder_id": note.folder_id,
            "note_order": note.note_order,
            "updated_at": note.updated_at.isoformat() if note.updated_at else None,
        }


@router.post("/api/notes/reorder")
async def reorder_note(payload: NoteReorderRequest, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        note_result = await session.execute(
            select(Note).where(
                Note.note_id == payload.note_id,
                Note.user_id == current_user.user_id,
            )
        )
        note = note_result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")

        target_folder_id = payload.target_folder_id
        if target_folder_id is not None:
            folder_result = await session.execute(
                select(NoteFolder).where(
                    NoteFolder.folder_id == target_folder_id,
                    NoteFolder.user_id == current_user.user_id,
                )
            )
            folder = folder_result.scalar_one_or_none()
            if folder is None:
                raise HTTPException(status_code=404, detail="目标文件夹不存在")

        old_folder_id = note.folder_id
        if old_folder_id != target_folder_id:
            note.title = await allocate_unique_note_title(
                session,
                current_user.user_id,
                target_folder_id,
                note.title,
                exclude_note_id=note.note_id,
            )
        note.folder_id = target_folder_id

        target_query = select(Note).where(
            Note.user_id == current_user.user_id,
            Note.note_id != note.note_id,
        )
        if target_folder_id is None:
            target_query = target_query.where(Note.folder_id.is_(None))
        else:
            target_query = target_query.where(Note.folder_id == target_folder_id)
        target_query = target_query.order_by(Note.note_order.asc(), Note.note_id.asc())
        target_result = await session.execute(target_query)
        target_notes = target_result.scalars().all()

        insert_index = len(target_notes)
        before_note_id = payload.before_note_id
        if before_note_id is not None:
            for idx, item in enumerate(target_notes):
                if item.note_id == before_note_id:
                    insert_index = idx
                    break

        target_notes.insert(insert_index, note)
        for idx, item in enumerate(target_notes):
            item.note_order = (idx + 1) * 10

        if old_folder_id != target_folder_id:
            await normalize_folder_note_order(session, current_user.user_id, old_folder_id)

        await session.commit()
        return {"ok": True}


@router.delete("/api/notes/{note_id}")
async def delete_note(note_id: int, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == current_user.user_id)
        )
        note = result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")

        await session.execute(
            delete(NoteLink).where(
                NoteLink.user_id == current_user.user_id,
                (NoteLink.source_note_id == note_id) | (NoteLink.target_note_id == note_id),
            )
        )
        await session.delete(note)
        await session.commit()
        return {"ok": True}


@router.get("/api/notes/{note_id}/links")
async def get_note_links(note_id: int, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        note_result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == current_user.user_id)
        )
        note = note_result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")

        out_result = await session.execute(
            select(Note.note_id, Note.title)
            .join(NoteLink, Note.note_id == NoteLink.target_note_id)
            .where(
                NoteLink.user_id == current_user.user_id,
                NoteLink.source_note_id == note_id,
            )
            .order_by(Note.updated_at.desc())
        )
        in_result = await session.execute(
            select(Note.note_id, Note.title)
            .join(NoteLink, Note.note_id == NoteLink.source_note_id)
            .where(
                NoteLink.user_id == current_user.user_id,
                NoteLink.target_note_id == note_id,
            )
            .order_by(Note.updated_at.desc())
        )
        outgoing = [{"note_id": int(row.note_id), "title": row.title} for row in out_result.all()]
        incoming = [{"note_id": int(row.note_id), "title": row.title} for row in in_result.all()]
        return {"outgoing": outgoing, "incoming": incoming}


@router.get("/api/graph/links")
async def get_graph_links(current_user: User = Depends(get_current_user)):
    """返回关系图谱所需数据：nodes + edges。"""
    async with session_maker() as session:
        notes_result = await session.execute(
            select(Note.note_id, Note.title).where(Note.user_id == current_user.user_id)
        )
        note_rows = notes_result.all()
        nodes = [{"note_id": int(row.note_id), "title": row.title} for row in note_rows]
        note_id_set = {n["note_id"] for n in nodes}

        edges_result = await session.execute(
            select(NoteLink.source_note_id, NoteLink.target_note_id).where(NoteLink.user_id == current_user.user_id)
        )
        edge_rows = edges_result.all()
        edges = [
            {
                "source_note_id": int(row.source_note_id),
                "target_note_id": int(row.target_note_id),
            }
            for row in edge_rows
            if int(row.source_note_id) in note_id_set and int(row.target_note_id) in note_id_set
        ]
        return {"nodes": nodes, "edges": edges}
