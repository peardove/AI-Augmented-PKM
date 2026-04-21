"""
认证相关的纯工具函数：密码哈希、Token 生成与解码、输入校验。
不依赖 FastAPI 路由状态，可在任何模块中安全导入。
"""
import base64
import hashlib
import hmac
import re
import secrets
import time

from fastapi import HTTPException

from .config import SECRET_KEY, TOKEN_EXPIRE_SECONDS


def validate_username(username: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_]{3,32}", username):
        raise HTTPException(
            status_code=400,
            detail="用户名只允许 3-32 位英文/数字/下划线",
        )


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
