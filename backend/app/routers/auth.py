"""
认证相关路由：注册、登录、查看我、改密、改昵称。
健康检查与文件上传也在此模块（均为独立功能，不依赖其他业务路由）。
"""
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select

from ..core.database import engine, pg_engine, session_maker
from ..core.deps import get_current_user
from ..core.security import (
    create_access_token,
    hash_password,
    validate_password,
    validate_username,
    verify_password,
)
from ..core.config import MAX_PARSED_CONTEXT_CHARS, MAX_UPLOAD_BYTES
from ..db import User, ping_db
from ..models.schemas import (
    AuthChangeNicknameRequest,
    AuthChangePasswordRequest,
    AuthLoginRequest,
    AuthRegisterRequest,
)
from ..pg_db import check_pgvector_extension, ping_pg
from ..services.file_parser import parse_uploaded_file_text

router = APIRouter()


@router.post("/api/auth/register")
async def register(payload: AuthRegisterRequest):
    username = payload.username.strip()
    password = payload.password.strip()
    nickname = payload.nickname.strip()
    validate_username(username)
    validate_password(password)
    if len(nickname) > 24:
        raise HTTPException(status_code=400, detail="昵称最多 24 个字符")
    async with session_maker() as session:
        exists = await session.execute(select(User).where(User.username == username))
        if exists.scalar_one_or_none() is not None:
            raise HTTPException(status_code=409, detail="用户名已存在")
        user = User(
            username=username,
            nickname=nickname or username,
            password_hash=hash_password(password),
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        token = create_access_token(user.user_id, user.username)
        return {
            "token": token,
            "user": {"user_id": user.user_id, "username": user.username, "nickname": user.nickname},
        }


@router.post("/api/auth/login")
async def login(payload: AuthLoginRequest):
    username = payload.username.strip()
    password = payload.password.strip()
    validate_username(username)
    if not password:
        raise HTTPException(status_code=400, detail="密码不能为空")
    async with session_maker() as session:
        result = await session.execute(select(User).where(User.username == username))
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=401, detail="用户名或密码错误")
        if not (user.password_hash or "").strip():
            user.password_hash = hash_password(password)
            await session.commit()
        elif not verify_password(password, user.password_hash or ""):
            raise HTTPException(status_code=401, detail="用户名或密码错误")
        token = create_access_token(user.user_id, user.username)
        if not (user.nickname or "").strip():
            user.nickname = user.username
            await session.commit()
        return {
            "token": token,
            "user": {"user_id": user.user_id, "username": user.username, "nickname": user.nickname},
        }


@router.get("/api/auth/me")
async def me(current_user: User = Depends(get_current_user)):
    return {
        "user_id": current_user.user_id,
        "username": current_user.username,
        "nickname": current_user.nickname,
    }


@router.post("/api/auth/change-password")
async def change_password(
    payload: AuthChangePasswordRequest,
    current_user: User = Depends(get_current_user),
):
    old_password = payload.old_password.strip()
    new_password = payload.new_password.strip()
    validate_password(new_password)
    if old_password == new_password:
        raise HTTPException(status_code=400, detail="新密码不能与旧密码相同")
    async with session_maker() as session:
        result = await session.execute(select(User).where(User.user_id == current_user.user_id))
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=401, detail="用户不存在，请重新登录")
        if (user.password_hash or "").strip() and not verify_password(old_password, user.password_hash):
            raise HTTPException(status_code=401, detail="旧密码错误")
        user.password_hash = hash_password(new_password)
        await session.commit()
        return {"ok": True}


@router.post("/api/auth/change-nickname")
async def change_nickname(
    payload: AuthChangeNicknameRequest,
    current_user: User = Depends(get_current_user),
):
    nickname = payload.nickname.strip()
    if not nickname:
        raise HTTPException(status_code=400, detail="昵称不能为空")
    if len(nickname) > 24:
        raise HTTPException(status_code=400, detail="昵称最多 24 个字符")
    async with session_maker() as session:
        result = await session.execute(select(User).where(User.user_id == current_user.user_id))
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=401, detail="用户不存在，请重新登录")
        user.nickname = nickname
        await session.commit()
        await session.refresh(user)
        return {
            "ok": True,
            "user": {
                "user_id": user.user_id,
                "username": user.username,
                "nickname": user.nickname,
            },
        }


@router.get("/api/health")
async def health():
    return {"ok": True}


@router.get("/api/db/ping")
async def db_ping():
    await ping_db(engine)
    return {"ok": True, "db": "mysql"}


@router.get("/api/pg/ping")
async def pg_ping():
    if pg_engine is None:
        return {
            "ok": False,
            "db": "postgresql",
            "enabled": False,
            "detail": "PG 未启用，请在 backend/.env 配置 PG_ENABLE / PG_DATABASE_URL",
        }
    await ping_pg(pg_engine)
    has_vector = await check_pgvector_extension(pg_engine)
    return {"ok": True, "db": "postgresql", "enabled": True, "pgvector": has_vector}


@router.post("/api/files/upload")
async def upload_context_file(
    file: UploadFile = File(...),
    _: User = Depends(get_current_user),
):
    filename = (file.filename or "").strip()
    if not filename:
        raise HTTPException(status_code=400, detail="文件名为空")
    suffix = Path(filename).suffix.lower()
    if suffix not in (".txt", ".md", ".markdown", ".docx", ".pdf"):
        if suffix == ".doc":
            raise HTTPException(status_code=400, detail="暂不支持 .doc（老格式），请先另存为 .docx")
        raise HTTPException(status_code=400, detail="仅支持 txt/md/docx/pdf 文件")

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="文件为空")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail=f"文件过大，单文件上限 {MAX_UPLOAD_BYTES // (1024 * 1024)}MB")

    try:
        extracted_text = parse_uploaded_file_text(filename, raw_bytes).strip()
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=400, detail=f"文件解析失败：{error}")

    if not extracted_text:
        raise HTTPException(status_code=400, detail="未提取到有效文本（可能是扫描版 PDF）")

    if len(extracted_text) > MAX_PARSED_CONTEXT_CHARS:
        extracted_text = extracted_text[:MAX_PARSED_CONTEXT_CHARS]

    preview = extracted_text[:280]
    return {
        "file_id": f"ctx_{secrets.token_hex(6)}",
        "filename": filename,
        "file_type": suffix.lstrip("."),
        "char_count": len(extracted_text),
        "text_preview": preview,
        "extracted_text": extracted_text,
    }
