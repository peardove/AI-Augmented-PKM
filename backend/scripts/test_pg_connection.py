"""一次性脚本：验证 PostgreSQL + pgvector 连通与建表。运行：python scripts/test_pg_connection.py"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=True)

from app.pg_db import (  # noqa: E402
    check_pgvector_extension,
    create_pg_engine,
    init_pg_db,
    ping_pg,
)


async def main() -> None:
    engine = create_pg_engine()
    await ping_pg(engine)
    print("SELECT 1: ok")
    print("pgvector extension:", await check_pgvector_extension(engine))
    await init_pg_db(engine)
    print("create_all: ok")


if __name__ == "__main__":
    asyncio.run(main())
