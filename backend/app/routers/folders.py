"""文件夹 CRUD 路由：/api/folders/*"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from ..core.database import session_maker
from ..core.deps import get_current_user
from ..db import Note, NoteFolder, User
from ..services.naming import folder_name_exists
from ..models.schemas import NoteFolderCreateRequest, NoteFolderRenameRequest

router = APIRouter()


@router.get("/api/folders")
async def get_folders(current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        result = await session.execute(
            select(NoteFolder)
            .where(NoteFolder.user_id == current_user.user_id)
            .order_by(NoteFolder.created_at.asc(), NoteFolder.folder_id.asc())
        )
        folders = result.scalars().all()
        return [
            {
                "folder_id": folder.folder_id,
                "folder_name": folder.folder_name,
                "created_at": folder.created_at.isoformat() if folder.created_at else None,
            }
            for folder in folders
        ]


@router.post("/api/folders")
async def create_folder(payload: NoteFolderCreateRequest, current_user: User = Depends(get_current_user)):
    folder_name = payload.folder_name.strip() or "未命名文件夹"
    if len(folder_name) > 60:
        raise HTTPException(status_code=400, detail="文件夹名称最多 60 个字符")
    async with session_maker() as session:
        if await folder_name_exists(session, current_user.user_id, folder_name):
            raise HTTPException(status_code=409, detail="已存在同名文件夹，请使用其他名称")
        folder = NoteFolder(user_id=current_user.user_id, folder_name=folder_name)
        session.add(folder)
        await session.commit()
        await session.refresh(folder)
        return {
            "folder_id": folder.folder_id,
            "folder_name": folder.folder_name,
            "created_at": folder.created_at.isoformat() if folder.created_at else None,
        }


@router.put("/api/folders/{folder_id}")
async def rename_folder(
    folder_id: int,
    payload: NoteFolderRenameRequest,
    current_user: User = Depends(get_current_user),
):
    folder_name = payload.folder_name.strip() or "未命名文件夹"
    if len(folder_name) > 60:
        raise HTTPException(status_code=400, detail="文件夹名称最多 60 个字符")
    async with session_maker() as session:
        result = await session.execute(
            select(NoteFolder).where(
                NoteFolder.folder_id == folder_id,
                NoteFolder.user_id == current_user.user_id,
            )
        )
        folder = result.scalar_one_or_none()
        if folder is None:
            raise HTTPException(status_code=404, detail="文件夹不存在")
        if await folder_name_exists(session, current_user.user_id, folder_name, exclude_folder_id=folder_id):
            raise HTTPException(status_code=409, detail="已存在同名文件夹，请使用其他名称")
        folder.folder_name = folder_name
        await session.commit()
        await session.refresh(folder)
        return {
            "folder_id": folder.folder_id,
            "folder_name": folder.folder_name,
            "created_at": folder.created_at.isoformat() if folder.created_at else None,
        }


@router.delete("/api/folders/{folder_id}")
async def delete_folder(folder_id: int, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        result = await session.execute(
            select(NoteFolder).where(
                NoteFolder.folder_id == folder_id,
                NoteFolder.user_id == current_user.user_id,
            )
        )
        folder = result.scalar_one_or_none()
        if folder is None:
            raise HTTPException(status_code=404, detail="文件夹不存在")

        notes_result = await session.execute(
            select(Note).where(
                Note.user_id == current_user.user_id,
                Note.folder_id == folder_id,
            )
        )
        for note in notes_result.scalars().all():
            note.folder_id = None

        await session.delete(folder)
        await session.commit()
        return {"ok": True}
