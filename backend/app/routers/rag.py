"""RAG 向量检索推荐路由：/api/rag/recommend-related"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy import text as sql_text

from ..core.config import LOCAL_EMBEDDING_MODEL_NAME
from ..core.database import pg_engine, pg_session_maker, session_maker
from ..core.deps import get_current_user
from ..db import Note, User
from ..models.schemas import RagRecommendRequest
from ..pg_db import NoteEmbeddingChunk, check_pgvector_extension
from ..services.embedding import create_embedding, get_embedding_model_error, is_embedding_model_loaded
from ..services.llm import vector_literal

router = APIRouter()


@router.post("/api/rag/recommend-related")
async def rag_recommend_related(payload: RagRecommendRequest, current_user: User = Depends(get_current_user)):
    if pg_engine is None or pg_session_maker is None:
        raise HTTPException(status_code=400, detail="PostgreSQL 未启用，无法执行 RAG 检索")

    has_vector = await check_pgvector_extension(pg_engine)
    if not has_vector:
        raise HTTPException(status_code=400, detail="pgvector 扩展未安装，无法执行 RAG 检索")

    content = (payload.note_content or "").strip()
    if not content:
        return {"related_notes": [], "message": "当前笔记内容为空，无法推荐相关文章"}

    threshold = min(max(float(payload.similarity_threshold or 0.75), 0.0), 1.0)
    max_results = min(max(int(payload.max_results or 3), 1), 3)

    if not is_embedding_model_loaded() and get_embedding_model_error():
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
            sql_text(
                """
                SELECT note_id, (embedding <=> CAST(:query_vec AS vector)) AS distance
                FROM note_embedding_chunks
                WHERE note_id <> :current_note_id
                  AND embedding IS NOT NULL
                ORDER BY embedding <=> CAST(:query_vec AS vector)
                LIMIT :candidate_limit
                """
            ),
            {"query_vec": literal, "current_note_id": payload.note_id, "candidate_limit": 50},
        )
        rows = result.fetchall()

    candidate_scores: dict[int, float] = {}
    for row in rows:
        note_id = int(row.note_id)
        similarity = 1.0 - float(row.distance)
        if similarity < threshold:
            continue
        prev = candidate_scores.get(note_id)
        if prev is None or similarity > prev:
            candidate_scores[note_id] = similarity

    if not candidate_scores:
        return {"related_notes": [], "message": "您的想法很新颖，暂时没有相关的文章哦。"}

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
            {"note_id": note_id, "title": title, "similarity": round(candidate_scores[note_id], 4)}
        )
        if len(related_notes) >= max_results:
            break

    if not related_notes:
        return {"related_notes": [], "message": "您的想法很新颖，暂时没有相关的文章哦。"}

    return {
        "related_notes": related_notes,
        "message": f"AI小助手发现这篇文章和这 {len(related_notes)} 篇文章有关联哦~",
    }
