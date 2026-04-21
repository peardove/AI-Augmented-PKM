"""
全局配置常量。
所有 os.getenv() 读取统一在此处完成，其他模块直接 import 常量即可。
注意：本模块在 main.py 调用 load_dotenv() 之后被 import，因此环境变量已正确载入。
"""
import os

# ── 认证 ──────────────────────────────────────────────
SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret-key-change-me").strip()
TOKEN_EXPIRE_SECONDS: int = int(os.getenv("TOKEN_EXPIRE_SECONDS", "1209600"))

# ── 上传与解析限制 ─────────────────────────────────────
MAX_UPLOAD_BYTES: int = int(os.getenv("MAX_UPLOAD_BYTES", "20971520"))  # 20MB
MAX_PARSED_CONTEXT_CHARS: int = int(os.getenv("MAX_PARSED_CONTEXT_CHARS", "20000"))

# ── LLM ───────────────────────────────────────────────
LLM_API_KEY: str = os.getenv("LLM_API_KEY", "").strip()
LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "").strip()
LLM_MODEL: str = os.getenv("LLM_MODEL", "deepseek-chat").strip()

# ── 本地 Embedding 模型 ────────────────────────────────
LOCAL_EMBEDDING_MODEL_NAME: str = os.getenv("LOCAL_EMBEDDING_MODEL", "BAAI/bge-small-zh-v1.5").strip()
LOCAL_EMBEDDING_MODEL_PATH: str = os.getenv("LOCAL_EMBEDDING_MODEL_PATH", "").strip()
