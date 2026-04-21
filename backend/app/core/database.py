"""
数据库引擎与 Session 工厂的统一管理模块。
main.py 的 lifespan 负责初始化，各 router 从此处获取 session_maker。
"""
from ..db import create_engine as _create_engine, create_session_maker as _create_session_maker
from ..pg_db import (
    create_pg_engine as _create_pg_engine,
    create_pg_session_maker as _create_pg_session_maker,
    pg_enabled,
)

engine = _create_engine()
session_maker = _create_session_maker(engine)

pg_engine = None
pg_session_maker = None

if pg_enabled():
    try:
        pg_engine = _create_pg_engine()
        pg_session_maker = _create_pg_session_maker(pg_engine)
    except Exception as exc:
        print(f"[WARN] PostgreSQL not ready, fallback to MySQL: {exc}")
