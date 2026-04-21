"""
FastAPI 依赖注入：当前登录用户。
各 router 通过 Depends(get_current_user) 获取已认证的用户对象。
"""
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from ..db import User
from .database import session_maker
from .security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="未登录，请先登录")
    token_data = decode_access_token(credentials.credentials)
    async with session_maker() as session:
        result = await session.execute(select(User).where(User.user_id == token_data["user_id"]))
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=401, detail="用户不存在，请重新登录")
        return user
