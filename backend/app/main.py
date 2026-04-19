import os
import json
import base64
import hashlib
import hmac
import re
import secrets
import time
import asyncio
from io import BytesIO
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncGenerator, Literal

from dotenv import load_dotenv

env_file_path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=env_file_path, override=True)

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from openai import AsyncOpenAI
from pydantic import BaseModel
from docx import Document
import fitz
from sentence_transformers import SentenceTransformer
from sqlalchemy import delete, desc, func, or_, select, text

from .db import (
    Note,
    NoteFolder,
    NoteLink,
    NoteChatMessage,
    NoteChatSession,
    User,
    create_engine,
    create_session_maker,
    ensure_default_user,
    init_db,
    ping_db,
)
from .pg_db import (
    NoteEmbeddingChunk,
    check_pgvector_extension,
    create_pg_engine,
    create_pg_session_maker,
    init_pg_db,
    pg_enabled,
    ping_pg,
)

engine = create_engine()
session_maker = create_session_maker(engine)

pg_engine = None
pg_session_maker = None
if pg_enabled():
    try:
        pg_engine = create_pg_engine()
        pg_session_maker = create_pg_session_maker(pg_engine)
    except Exception as exc:
        print(f"[WARN] PostgreSQL not ready, fallback to MySQL: {exc}")

local_embedding_model = None
local_embedding_model_error = ""
LOCAL_EMBEDDING_MODEL_NAME = os.getenv("LOCAL_EMBEDDING_MODEL", "BAAI/bge-small-zh-v1.5").strip()
LOCAL_EMBEDDING_MODEL_PATH = os.getenv("LOCAL_EMBEDDING_MODEL_PATH", "").strip()


def resolve_local_embedding_source() -> str:
    """
    优先使用 .env 中配置的本地绝对路径；
    未配置路径时，回退到 LOCAL_EMBEDDING_MODEL（通常是已缓存模型名）。
    """
    if LOCAL_EMBEDDING_MODEL_PATH:
        configured = Path(LOCAL_EMBEDDING_MODEL_PATH).expanduser()
        if not configured.is_absolute():
            raise RuntimeError(
                "LOCAL_EMBEDDING_MODEL_PATH 必须是本地绝对路径，例如 D:/AI_Models_Cache/models--BAAI--bge-small-zh-v1.5"
            )
        if not configured.exists():
            raise RuntimeError(
                f"LOCAL_EMBEDDING_MODEL_PATH 不存在：{configured}"
            )
        return str(configured)
    return LOCAL_EMBEDDING_MODEL_NAME


def get_local_embedding_model() -> SentenceTransformer:
    global local_embedding_model
    global local_embedding_model_error
    if local_embedding_model is None:
        try:
            model_source = resolve_local_embedding_source()
            # 强制只读取本地文件，避免启动时访问 HuggingFace 网络。
            local_embedding_model = SentenceTransformer(
                model_source,
                local_files_only=True,
            )
            local_embedding_model_error = ""
        except Exception as error:
            local_embedding_model_error = str(error)
            raise RuntimeError(local_embedding_model_error)
    return local_embedding_model


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db(engine)
    async with session_maker() as session:
        await ensure_default_user(session)
    if pg_engine is not None:
        try:
            await init_pg_db(pg_engine)
        except Exception as exc:
            print(f"[WARN] PostgreSQL init failed, RAG disabled: {exc}")
        try:
            # 启动阶段预加载本地 embedding 模型，避免首次检索长时间等待。
            await asyncio.to_thread(get_local_embedding_model)
        except Exception as exc:
            print(f"[WARN] Local embedding model preload failed: {exc}")
    yield


app = FastAPI(title="AI-Augmented PKM API (MVP)", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
bearer_scheme = HTTPBearer(auto_error=False)
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me").strip()
TOKEN_EXPIRE_SECONDS = int(os.getenv("TOKEN_EXPIRE_SECONDS", "1209600"))
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", "20971520"))  # 20MB
MAX_PARSED_CONTEXT_CHARS = int(os.getenv("MAX_PARSED_CONTEXT_CHARS", "20000"))


class NoteCreateRequest(BaseModel):
    title: str = "鏈懡鍚嶇瑪璁?"
    content_md: str = ""
    folder_id: int | None = None


class NoteUpdateRequest(BaseModel):
    title: str
    content_md: str
    folder_id: int | None = None


class NoteReorderRequest(BaseModel):
    note_id: int
    target_folder_id: int | None = None
    before_note_id: int | None = None


class ChatMessage(BaseModel):
    role: str
    content: str


class AgentChatRequest(BaseModel):
    messages: list[ChatMessage]
    current_note_content: str
    assistant_mode: str = "dialogue"
    scene_mode: str = "study"
    additional_context: str = ""


class TypoProofreadRequest(BaseModel):
    note_title: str = ""
    note_content: str


class GrammarProofreadRequest(BaseModel):
    note_title: str = ""
    note_content: str


class NoteAugmentRequest(BaseModel):
    note_title: str = ""
    note_content: str
    user_prompt: str = ""
    assistant_mode: str = "assist"
    scene_mode: str = "study"
    additional_context: str = ""


class RagRecommendRequest(BaseModel):
    note_id: int
    note_title: str = ""
    note_content: str
    similarity_threshold: float = 0.75
    max_results: int = 3


class ChatHistoryRequest(BaseModel):
    messages: list[ChatMessage]


class ChatSessionCreateRequest(BaseModel):
    session_title: str = "新会话"
    assistant_mode: Literal["dialogue", "assist", "supervisor"] = "dialogue"
    scene_mode: Literal["study", "diary"] = "study"


class ChatSessionMessagesUpdateRequest(BaseModel):
    messages: list[ChatMessage]


class ChatSessionRenameRequest(BaseModel):
    session_title: str


class ChatSessionAutoTitleRequest(BaseModel):
    messages: list[ChatMessage]
    force: bool = False


class NoteFolderCreateRequest(BaseModel):
    folder_name: str


class NoteFolderRenameRequest(BaseModel):
    folder_name: str


class AuthRegisterRequest(BaseModel):
    username: str
    password: str
    nickname: str = ""


class AuthLoginRequest(BaseModel):
    username: str
    password: str


class AuthChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str


class AuthChangeNicknameRequest(BaseModel):
    nickname: str


WIKILINK_PATTERN = re.compile(r"\[\[([^\[\]\n]+?)\]\]")


def extract_wikilink_titles(content_md: str) -> list[str]:
    titles: list[str] = []
    seen: set[str] = set()
    for match in WIKILINK_PATTERN.finditer(content_md or ""):
        title = match.group(1).strip()
        if not title:
            continue
        norm = title.casefold()
        if norm in seen:
            continue
        seen.add(norm)
        titles.append(title)
    return titles


async def sync_note_links(session, note_id: int, user_id: int, content_md: str) -> None:
    await session.execute(
        delete(NoteLink).where(
            NoteLink.user_id == user_id,
            NoteLink.source_note_id == note_id,
        )
    )
    titles = extract_wikilink_titles(content_md)
    if not titles:
        return

    result = await session.execute(
        select(Note.note_id, Note.title).where(
            Note.user_id == user_id,
            Note.title.in_(titles),
        )
    )
    matched = result.all()
    title_to_note_id = {str(row.title).casefold(): int(row.note_id) for row in matched}

    for title in titles:
        target_id = title_to_note_id.get(title.casefold())
        if not target_id or target_id == note_id:
            continue
        session.add(
            NoteLink(
                user_id=user_id,
                source_note_id=note_id,
                target_note_id=target_id,
            )
        )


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


def validate_username(username: str) -> None:
    # 业界常见约束：账号名仅允许英文字母、数字和下划线。
    if not re.fullmatch(r"[A-Za-z0-9_]{3,32}", username):
        raise HTTPException(
            status_code=400,
            detail="用户名只允许 3-32 位英文/数字/下划线",
        )


def decode_text_bytes(raw_bytes: bytes) -> str:
    for encoding in ("utf-8", "utf-8-sig", "gb18030", "gbk"):
        try:
            return raw_bytes.decode(encoding)
        except Exception:
            continue
    return raw_bytes.decode("utf-8", errors="ignore")


def parse_uploaded_file_text(filename: str, raw_bytes: bytes) -> str:
    suffix = Path(filename or "").suffix.lower()
    if suffix in (".txt", ".md", ".markdown"):
        return decode_text_bytes(raw_bytes)
    if suffix == ".docx":
        document = Document(BytesIO(raw_bytes))
        lines: list[str] = []
        for paragraph in document.paragraphs:
            text_line = (paragraph.text or "").strip()
            if text_line:
                lines.append(text_line)
        for table in document.tables:
            for row in table.rows:
                cells = [((cell.text or "").strip()) for cell in row.cells]
                cells = [cell for cell in cells if cell]
                if cells:
                    lines.append(" | ".join(cells))
        return "\n".join(lines)
    if suffix == ".pdf":
        doc = fitz.open(stream=raw_bytes, filetype="pdf")
        pages: list[str] = []
        for page in doc:
            pages.append(page.get_text("text"))
        return "\n".join(pages)
    if suffix == ".doc":
        raise HTTPException(status_code=400, detail="暂不支持 .doc（老格式），请先另存为 .docx 后再上传")
    raise HTTPException(status_code=400, detail="暂不支持该文件类型，仅支持 txt/md/docx/pdf")


def validate_password(password: str) -> None:
    if len(password) < 8 or len(password) > 64:
        raise HTTPException(status_code=400, detail="密码长度需为 8-64 位")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise HTTPException(status_code=400, detail="密码需同时包含字母和数字")


def hash_password(password: str) -> str:
    salt = secrets.token_hex(8)
    digest = hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, digest = stored_hash.split("$", 1)
    except ValueError:
        return False
    expected = hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()
    return hmac.compare_digest(digest, expected)


def create_access_token(user_id: int, username: str) -> str:
    expire_at = int(time.time()) + TOKEN_EXPIRE_SECONDS
    payload = f"{user_id}|{username}|{expire_at}"
    signature = hmac.new(SECRET_KEY.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    raw = f"{payload}|{signature}"
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("utf-8")


def decode_access_token(token: str) -> dict:
    try:
        raw = base64.urlsafe_b64decode(token.encode("utf-8")).decode("utf-8")
        user_id_str, username, expire_at_str, signature = raw.split("|", 3)
        payload = f"{user_id_str}|{username}|{expire_at_str}"
        expected_signature = hmac.new(
            SECRET_KEY.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(signature, expected_signature):
            raise ValueError("bad signature")
        expire_at = int(expire_at_str)
        if expire_at < int(time.time()):
            raise ValueError("expired")
        return {"user_id": int(user_id_str), "username": username}
    except Exception:
        raise HTTPException(status_code=401, detail="登录状态无效，请重新登录")


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
):
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="未登录，请先登录")
    token_data = decode_access_token(credentials.credentials)
    async with session_maker() as session:
        result = await session.execute(select(User).where(User.user_id == token_data["user_id"]))
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=401, detail="用户不存在，请重新登录")
        return user


@app.post("/api/auth/register")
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


@app.post("/api/auth/login")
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
        # 閸忕厧顔?MVP 闂冭埖顔岄崚婵嗩潗閸栨牜娈?default_user閿涘牆褰查懗鑺ョ梾閺堝顔曠純顔肩槕閻緤绱氶妴?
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


@app.get("/api/auth/me")
async def me(current_user: User = Depends(get_current_user)):
    return {
        "user_id": current_user.user_id,
        "username": current_user.username,
        "nickname": current_user.nickname,
    }


@app.post("/api/auth/change-password")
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


@app.post("/api/auth/change-nickname")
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


@app.get("/api/health")
async def health():
    return {"ok": True}


@app.get("/api/db/ping")
async def db_ping():
    await ping_db(engine)
    return {"ok": True, "db": "mysql"}


@app.get("/api/pg/ping")
async def pg_ping():
    if pg_engine is None:
        return {
            "ok": False,
            "db": "postgresql",
            "enabled": False,
            "detail": "PG 閺堫亜鎯庨悽銊﹀灗鏉╃偞甯存径杈Е閿涘矁顕Λ鈧弻?backend/.env 娑?PG_ENABLE / PG_DATABASE_URL",
        }
    await ping_pg(pg_engine)
    has_vector = await check_pgvector_extension(pg_engine)
    return {"ok": True, "db": "postgresql", "enabled": True, "pgvector": has_vector}


@app.post("/api/files/upload")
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


@app.get("/api/folders")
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


@app.post("/api/folders")
async def create_folder(payload: NoteFolderCreateRequest, current_user: User = Depends(get_current_user)):
    folder_name = payload.folder_name.strip() or "未命名文件夹"
    if len(folder_name) > 60:
        raise HTTPException(status_code=400, detail="文件夹名称最多 60 个字符")
    async with session_maker() as session:
        folder = NoteFolder(
            user_id=current_user.user_id,
            folder_name=folder_name,
        )
        session.add(folder)
        await session.commit()
        await session.refresh(folder)
        return {
            "folder_id": folder.folder_id,
            "folder_name": folder.folder_name,
            "created_at": folder.created_at.isoformat() if folder.created_at else None,
        }


@app.put("/api/folders/{folder_id}")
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
        folder.folder_name = folder_name
        await session.commit()
        await session.refresh(folder)
        return {
            "folder_id": folder.folder_id,
            "folder_name": folder.folder_name,
            "created_at": folder.created_at.isoformat() if folder.created_at else None,
        }


@app.delete("/api/folders/{folder_id}")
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


@app.get("/api/notes")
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


@app.get("/api/notes/search")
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


@app.post("/api/notes")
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
        note = Note(
            user_id=current_user.user_id,
            title=payload.title.strip() or "未命名笔记",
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


@app.get("/api/notes/{note_id}")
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


@app.put("/api/notes/{note_id}")
async def update_note(note_id: int, payload: NoteUpdateRequest, current_user: User = Depends(get_current_user)):
    async with session_maker() as session:
        result = await session.execute(
            select(Note).where(Note.note_id == note_id, Note.user_id == current_user.user_id)
        )
        note = result.scalar_one_or_none()
        if note is None:
            raise HTTPException(status_code=404, detail="笔记不存在")

        note.title = payload.title.strip() or "未命名笔记"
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
            if note.folder_id != payload.folder_id:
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


@app.post("/api/notes/reorder")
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


@app.delete("/api/notes/{note_id}")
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


@app.get("/api/notes/{note_id}/links")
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


@app.get("/api/graph/links")
async def get_graph_links(current_user: User = Depends(get_current_user)):
    """
    返回关系图谱所需数据：nodes + edges。
    - nodes：当前用户全部笔记
    - edges：当前用户全部双向链接关系（note_links）
    """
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


@app.get("/api/notes/{note_id}/chat-sessions")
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


@app.post("/api/notes/{note_id}/chat-sessions")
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


@app.put("/api/chat-sessions/{session_id}")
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


@app.delete("/api/chat-sessions/{session_id}")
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


@app.post("/api/chat-sessions/{session_id}/auto-title")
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
            "messages": [
                {"role": item.role, "content": item.content}
                for item in messages
            ],
        }


@app.put("/api/chat-sessions/{session_id}/messages")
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


@app.put("/api/notes/{note_id}/chat-history")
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


def build_openai_client() -> AsyncOpenAI:
    llm_api_key = os.getenv("LLM_API_KEY", "").strip()
    llm_base_url = os.getenv("LLM_BASE_URL", "").strip()
    if not llm_api_key or not llm_base_url:
        raise HTTPException(
            status_code=500,
            detail="LLM_API_KEY 或 LLM_BASE_URL 未配置，请先检查 backend/.env",
        )
    return AsyncOpenAI(api_key=llm_api_key, base_url=llm_base_url)


def vector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{float(v):.8f}" for v in values) + "]"


async def create_embedding(text_content: str) -> list[float]:
    content = (text_content or "").strip()
    if not content:
        return []
    # MVP：限制文本长度，避免 embedding 请求过大。
    content = content[:8000]
    model = get_local_embedding_model()
    embedding = await asyncio.to_thread(
        model.encode,
        content,
        normalize_embeddings=True,
    )
    if embedding is None:
        return []
    return [float(x) for x in embedding.tolist()]


def sse_event(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def try_parse_json_object(raw_text: str) -> dict:
    text = (raw_text or "").strip()
    if not text:
        return {}
    try:
        return json.loads(text)
    except Exception:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return {}
    snippet = text[start : end + 1]
    try:
        return json.loads(snippet)
    except Exception:
        return {}


def strip_supervisor_ops_block(raw_text: str) -> str:
    text = raw_text or ""
    cleaned = re.sub(r"```(?:ops|json)?\s*[\s\S]*?```", "", text, flags=re.IGNORECASE).strip()
    return cleaned


def extract_supervisor_operations(raw_text: str) -> list[dict]:
    text = (raw_text or "").strip()
    if not text:
        return []
    # 兼容匹配 ```json, ```ops, 或者直接是 ``` 包裹的 JSON
    match = re.search(r"```(?:ops|json)?\s*([\s\S]*?)\s*```", text, flags=re.IGNORECASE)
    if not match:
        return []
    candidate = match.group(1).strip()
    obj = try_parse_json_object(candidate)
    ops = obj.get("operations") if isinstance(obj, dict) else None
    if not isinstance(ops, list):
        return []
    valid: list[dict] = []
    for item in ops:
        if isinstance(item, dict):
            valid.append(item)
    return valid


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


async def execute_supervisor_operations(operations: list[dict], user_id: int) -> list[dict]:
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


@app.post("/api/agent/chat")
async def agent_chat(payload: AgentChatRequest, current_user: User = Depends(get_current_user)):
    client = build_openai_client()
    model_name = os.getenv("LLM_MODEL", "deepseek-chat").strip()
    system_prompt = (
        "你是一个智能伴写助手。请优先依据用户提供的笔记内容回答问题或进行润色、总结。"
        "如果用户问题与笔记有关，先基于笔记作答，不要忽略笔记上下文。"
    )
    assistant_mode = (payload.assistant_mode or "dialogue").strip().lower()
    scene_mode = (payload.scene_mode or "study").strip().lower()

    if assistant_mode == "assist":
        assistant_mode_prompt = "当前为【智能伴写】模式：优先给出结构化建议，如错别字、语病、表达优化和补充段落。"
    elif assistant_mode == "supervisor":
        assistant_mode_prompt = (
            "当前为【超管模式】：你可以基于用户指令执行文件管理操作。允许操作包括："
            "1) 新建文件夹(create_folder)；2) 新建笔记(create_note/create_file)；"
            "3) 写入笔记(write_note/write_file，支持 replace/append)；4) 移动笔记(move_note/move_file)。"
            "严禁删除任何数据。"
        )
    else:
        assistant_mode_prompt = "当前为【对话】模式：优先直接回答用户问题，保持自然交流。"
    scene_mode_prompt = (
        "当前为【日记】场景：语气更温和，强调情绪支持、陪伴和可执行建议。"
        if scene_mode == "diary"
        else "当前为【学习】场景：强调知识讲解、概念拆解和例子说明。"
    )
    mode_label = (
        "智能伴写"
        if assistant_mode == "assist"
        else "超管模式"
        if assistant_mode == "supervisor"
        else "对话模式"
    )
    mode_snapshot_prompt = (
        f"当前模式快照：功能模式={mode_label}；"
        f"场景模式={'日记模式' if scene_mode == 'diary' else '学习模式'}。"
        "如果用户询问“你现在是什么模式/当前模式/你是什么模式”，"
        "你必须在第一句话中严格按以下格式回答："
        f"【模式确认】功能模式：{mode_label}；场景模式：{'日记模式' if scene_mode == 'diary' else '学习模式'}。"
        "然后再继续回答用户问题。"
    )

    composed_messages = [
        {"role": "system", "content": system_prompt},
        {"role": "system", "content": assistant_mode_prompt},
        {"role": "system", "content": scene_mode_prompt},
        {"role": "system", "content": mode_snapshot_prompt},
        {
            "role": "system",
            "content": f"当前笔记全文如下：\n{payload.current_note_content}",
        },
    ]
    extra_context = (payload.additional_context or "").strip()
    if extra_context:
        composed_messages.append(
            {
                "role": "system",
                "content": f"用户额外上传的文件上下文如下：\n{extra_context}",
            }
        )
    for msg in payload.messages:
        composed_messages.append(
            {
                "role": msg.role,
                "content": msg.content,
            }
        )

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            if assistant_mode == "supervisor":
                composed_messages.append(
                    {
                        "role": "system",
                        "content": (
                            "当你认为需要执行知识库操作时，请在回答末尾追加一个 JSON 代码块，格式严格如下：\n"
                            "```json\n"
                            '{"operations":[{"type":"create_folder","folder_name":"示例"}]}\n'
                            "```\n"
                            "可选 type: create_folder, create_note, create_file, write_note, write_file, move_note, move_file。\n"
                            "如果无需执行操作，则不要输出 JSON 代码块。"
                        ),
                    }
                )
                completion = await client.chat.completions.create(
                    model=model_name,
                    messages=composed_messages,
                    stream=False,
                    temperature=0.4,
                )
                raw_text = ""
                if completion.choices and completion.choices[0].message:
                    raw_text = completion.choices[0].message.content or ""
                operations = extract_supervisor_operations(raw_text)
                execution_results = await execute_supervisor_operations(operations, current_user.user_id)
                plain_text = strip_supervisor_ops_block(raw_text)
                if execution_results:
                    summary_lines = ["", "【超管执行结果】"]
                    for item in execution_results:
                        status = item.get("status")
                        op_type = item.get("type", "unknown")
                        if status == "ok":
                            summary_lines.append(f"- ✅ {op_type} 执行成功")
                        elif status == "skipped":
                            summary_lines.append(f"- ⏭️ {op_type} 已跳过：{item.get('reason', '无')}")
                        else:
                            summary_lines.append(f"- ❌ {op_type} 执行失败：{item.get('reason', '未知错误')}")
                    plain_text = (plain_text + "\n" + "\n".join(summary_lines)).strip()
                if not plain_text:
                    plain_text = "我已处理你的请求。"
                yield sse_event({"type": "token", "content": plain_text})
                yield sse_event(
                    {
                        "type": "supervisor_ops",
                        "results": execution_results,
                        "applied": any(item.get("status") == "ok" for item in execution_results),
                    }
                )
            else:
                stream = await client.chat.completions.create(
                    model=model_name,
                    messages=composed_messages,
                    stream=True,
                    temperature=0.7,
                )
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


@app.post("/api/agent/proofread/typos")
async def proofread_typos(payload: TypoProofreadRequest, _: User = Depends(get_current_user)):
    content = (payload.note_content or "").strip()
    if not content:
        return {"issues": []}

    client = build_openai_client()
    model_name = os.getenv("LLM_MODEL", "deepseek-chat").strip()
    title = (payload.note_title or "").strip()

    system_prompt = (
        "你是中文文本校对助手。只做“错别字/错词/明显笔误”检测，不做大段改写。"
        "输出必须是严格 JSON，不要输出 Markdown 代码块。"
    )
    user_prompt = (
        "请检查下面文本中的错别字或明显笔误，返回 JSON 对象，格式如下：\n"
        '{ "issues": ['
        '{ "wrong": "原错误文本", "suggestion": "建议替换文本", "start": 12, "end": 14, "explanation": "简短原因" }'
        "] }\n"
        "要求：\n"
        "1) start/end 是基于“正文”字符串的 0-based 半开区间 [start,end)。\n"
        "2) 只返回有把握的错误，最多 20 条。\n"
        "3) 若没有问题，返回 {\"issues\":[]}。\n"
        "4) 不要输出除 JSON 之外的任何文字。\n\n"
        f"标题：{title or '未命名'}\n"
        f"正文：\n{content}"
    )

    try:
        completion = await client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            stream=False,
            temperature=0.1,
        )
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"校对请求失败：{error}")

    raw_text = ""
    if completion.choices and completion.choices[0].message:
        raw_text = completion.choices[0].message.content or ""
    parsed = try_parse_json_object(raw_text)
    raw_issues = parsed.get("issues", []) if isinstance(parsed, dict) else []
    if not isinstance(raw_issues, list):
        raw_issues = []

    issues: list[dict] = []
    for item in raw_issues[:20]:
        if not isinstance(item, dict):
            continue
        wrong = str(item.get("wrong", "")).strip()
        suggestion = str(item.get("suggestion", "")).strip()
        explanation = str(item.get("explanation", "")).strip()
        start = item.get("start", -1)
        end = item.get("end", -1)
        if not wrong or not suggestion or wrong == suggestion:
            continue
        if not isinstance(start, int):
            start = -1
        if not isinstance(end, int):
            end = -1
        issues.append(
            {
                "wrong": wrong,
                "suggestion": suggestion,
                "start": start,
                "end": end,
                "explanation": explanation,
            }
        )

    return {"issues": issues}


@app.post("/api/agent/proofread/grammar")
async def proofread_grammar(payload: GrammarProofreadRequest, _: User = Depends(get_current_user)):
    content = (payload.note_content or "").strip()
    if not content:
        return {"issues": []}

    client = build_openai_client()
    model_name = os.getenv("LLM_MODEL", "deepseek-chat").strip()
    title = (payload.note_title or "").strip()

    system_prompt = (
        "你是中文病句校对助手。专注识别语序不当、搭配不当、成分残缺、指代不清等病句。"
        "输出必须是严格 JSON，不要输出 Markdown 代码块。"
    )
    user_prompt = (
        "请检查下面文本中的病句，返回 JSON 对象，格式如下：\n"
        '{ "issues": ['
        '{ "original": "原句或问题片段", "suggestion": "建议改写", "start": 12, "end": 20, "explanation": "简短原因" }'
        "] }\n"
        "要求：\n"
        "1) start/end 是基于“正文”字符串的 0-based 半开区间 [start,end)。\n"
        "2) 仅返回你有把握的病句，最多 20 条。\n"
        "3) 若没有问题，返回 {\"issues\":[]}。\n"
        "4) 不要输出除 JSON 之外的任何文字。\n\n"
        f"标题：{title or '未命名'}\n"
        f"正文：\n{content}"
    )

    try:
        completion = await client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            stream=False,
            temperature=0.2,
        )
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"病句检测失败：{error}")

    raw_text = ""
    if completion.choices and completion.choices[0].message:
        raw_text = completion.choices[0].message.content or ""
    parsed = try_parse_json_object(raw_text)
    raw_issues = parsed.get("issues", []) if isinstance(parsed, dict) else []
    if not isinstance(raw_issues, list):
        raw_issues = []

    issues: list[dict] = []
    for item in raw_issues[:20]:
        if not isinstance(item, dict):
            continue
        original = str(item.get("original", "")).strip()
        suggestion = str(item.get("suggestion", "")).strip()
        explanation = str(item.get("explanation", "")).strip()
        start = item.get("start", -1)
        end = item.get("end", -1)
        if not original or not suggestion or original == suggestion:
            continue
        if not isinstance(start, int):
            start = -1
        if not isinstance(end, int):
            end = -1
        issues.append(
            {
                "original": original,
                "suggestion": suggestion,
                "start": start,
                "end": end,
                "explanation": explanation,
            }
        )

    return {"issues": issues}


@app.post("/api/agent/augment-note")
async def augment_note(payload: NoteAugmentRequest, _: User = Depends(get_current_user)):
    content = (payload.note_content or "").strip()
    if not content:
        raise HTTPException(status_code=400, detail="正文为空，请先输入笔记内容")

    client = build_openai_client()
    model_name = os.getenv("LLM_MODEL", "deepseek-chat").strip()

    assistant_mode = (payload.assistant_mode or "assist").strip().lower()
    scene_mode = (payload.scene_mode or "study").strip().lower()
    user_prompt = (payload.user_prompt or "").strip()
    note_title = (payload.note_title or "").strip()

    if assistant_mode == "assist":
        assistant_hint = "当前是智能伴写模式：请输出可直接放入笔记的补充内容。"
    else:
        assistant_hint = "当前是对话模式：请仍输出可直接放入笔记的补充内容，但更偏解释型。"

    if scene_mode == "diary":
        scene_hint = (
            "当前是日记模式：语气温和，有同理心，先认可用户感受，再给出简短可执行建议。"
        )
    else:
        scene_hint = (
            "当前是学习模式：给出结构化知识点、简短总结、必要时用要点列表。"
        )

    prompt_hint = (
        f"用户提示词：{user_prompt}"
        if user_prompt
        else "用户未提供额外提示词，请基于正文自动给出最有价值的补充。"
    )

    system_prompt = (
        "你是笔记软件中的智能伴写助手。你的输出会被直接追加到用户正文下方的 AI 补充区。"
        "要求：仅输出 Markdown 正文，不要输出代码块围栏，不要包含“以下是”之类客套开场。"
        "控制在 120-260 字，内容具体，不空泛。"
    )
    user_message = (
        f"{assistant_hint}\n"
        f"{scene_hint}\n"
        f"{prompt_hint}\n\n"
        f"笔记标题：{note_title or '未命名笔记'}\n"
        f"笔记正文：\n{content}\n\n"
        f"用户上传的额外上下文：\n{(payload.additional_context or '').strip() or '无'}"
    )

    try:
        completion = await client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            stream=False,
            temperature=0.7,
        )
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"生成补充失败：{error}")

    text = ""
    if completion.choices and completion.choices[0].message:
        text = (completion.choices[0].message.content or "").strip()
    if not text:
        raise HTTPException(status_code=502, detail="生成补充失败：模型返回为空")

    return {"supplement_markdown": text}


@app.post("/api/rag/recommend-related")
async def rag_recommend_related(payload: RagRecommendRequest, current_user: User = Depends(get_current_user)):
    if pg_engine is None or pg_session_maker is None:
        raise HTTPException(status_code=400, detail="PostgreSQL 未启用，无法执行 RAG 检索")

    has_vector = await check_pgvector_extension(pg_engine)
    if not has_vector:
        raise HTTPException(status_code=400, detail="pgvector 扩展未安装，无法执行 RAG 检索")

    content = (payload.note_content or "").strip()
    if not content:
        return {
            "related_notes": [],
            "message": "当前笔记内容为空，无法推荐相关文章",
        }

    threshold = float(payload.similarity_threshold or 0.75)
    threshold = min(max(threshold, 0.0), 1.0)
    max_results = int(payload.max_results or 3)
    max_results = min(max(max_results, 1), 3)

    if local_embedding_model is None and local_embedding_model_error:
        raise HTTPException(
            status_code=502,
            detail=(
                "本地 embedding 模型加载失败，请先确保可下载 "
                f"{LOCAL_EMBEDDING_MODEL_NAME}（或配置 HuggingFace 网络访问）后重试。"
            ),
        )

    try:
        embedding = await create_embedding(content)
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"生成本地向量失败：{error}")
    if not embedding:
        return {"related_notes": [], "message": "未生成有效向量，暂时无法推荐"}

    async with pg_session_maker() as pg_session:
        await pg_session.execute(delete(NoteEmbeddingChunk).where(NoteEmbeddingChunk.note_id == payload.note_id))
        pg_session.add(
            NoteEmbeddingChunk(
                note_id=payload.note_id,
                chunk_index=0,
                content=content[:1200],
                embedding=embedding,
            )
        )
        await pg_session.commit()

        literal = vector_literal(embedding)
        result = await pg_session.execute(
            text(
                """
                SELECT note_id, (embedding <=> CAST(:query_vec AS vector)) AS distance
                FROM note_embedding_chunks
                WHERE note_id <> :current_note_id
                  AND embedding IS NOT NULL
                ORDER BY embedding <=> CAST(:query_vec AS vector)
                LIMIT :candidate_limit
                """
            ),
            {
                "query_vec": literal,
                "current_note_id": payload.note_id,
                "candidate_limit": 50,
            },
        )
        rows = result.fetchall()

    candidate_scores: dict[int, float] = {}
    for row in rows:
        note_id = int(row.note_id)
        distance = float(row.distance)
        similarity = 1.0 - distance
        if similarity < threshold:
            continue
        prev = candidate_scores.get(note_id)
        if prev is None or similarity > prev:
            candidate_scores[note_id] = similarity

    if not candidate_scores:
        return {
            "related_notes": [],
            "message": "您的想法很新颖，暂时没有相关的文章哦。",
        }

    ordered_ids = sorted(candidate_scores.keys(), key=lambda x: candidate_scores[x], reverse=True)

    async with session_maker() as session:
        notes_result = await session.execute(
            select(Note.note_id, Note.title).where(
                Note.user_id == current_user.user_id,
                Note.note_id.in_(ordered_ids),
            )
        )
        note_rows = notes_result.all()

    title_map = {int(row.note_id): str(row.title) for row in note_rows}
    related_notes: list[dict] = []
    for note_id in ordered_ids:
        title = title_map.get(note_id)
        if not title:
            continue
        related_notes.append(
            {
                "note_id": note_id,
                "title": title,
                "similarity": round(candidate_scores[note_id], 4),
            }
        )
        if len(related_notes) >= max_results:
            break

    if not related_notes:
        return {
            "related_notes": [],
            "message": "您的想法很新颖，暂时没有相关的文章哦。",
        }

    return {
        "related_notes": related_notes,
        "message": f"AI小助手发现这篇文章和这 {len(related_notes)} 篇文章有关联哦~",
    }

