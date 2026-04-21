"""
LLM 相关工具函数：构建 OpenAI 客户端、SSE 帧、JSON 解析、Supervisor 指令解析。
"""
import json
import re

from fastapi import HTTPException
from openai import AsyncOpenAI

from ..core.config import LLM_API_KEY, LLM_BASE_URL


def build_openai_client() -> AsyncOpenAI:
    if not LLM_API_KEY or not LLM_BASE_URL:
        raise HTTPException(
            status_code=500,
            detail="LLM_API_KEY 或 LLM_BASE_URL 未配置，请先检查 backend/.env",
        )
    return AsyncOpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)


def vector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{float(v):.8f}" for v in values) + "]"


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
