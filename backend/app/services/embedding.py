"""
本地 Embedding 模型的懒加载与推理工具。
全局单例模型，首次调用时加载，后续复用。
"""
import asyncio
from pathlib import Path

from sentence_transformers import SentenceTransformer

from ..core.config import LOCAL_EMBEDDING_MODEL_NAME, LOCAL_EMBEDDING_MODEL_PATH

_local_embedding_model: SentenceTransformer | None = None
_local_embedding_model_error: str = ""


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
    global _local_embedding_model, _local_embedding_model_error
    if _local_embedding_model is None:
        try:
            model_source = resolve_local_embedding_source()
            _local_embedding_model = SentenceTransformer(
                model_source,
                local_files_only=True,
            )
            _local_embedding_model_error = ""
        except Exception as error:
            _local_embedding_model_error = str(error)
            raise RuntimeError(_local_embedding_model_error)
    return _local_embedding_model


def get_embedding_model_error() -> str:
    return _local_embedding_model_error


def is_embedding_model_loaded() -> bool:
    return _local_embedding_model is not None


async def create_embedding(text_content: str) -> list[float]:
    content = (text_content or "").strip()
    if not content:
        return []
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
