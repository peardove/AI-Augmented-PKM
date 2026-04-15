import asyncio
import sys
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import User, hash_password, session_maker


async def main() -> None:
    username = "admin"
    new_password = "as20040422"
    async with session_maker() as session:
        result = await session.execute(select(User).where(User.username == username))
        user = result.scalar_one_or_none()
        if user is None:
            print("user_not_found")
            return
        user.password_hash = hash_password(new_password)
        await session.commit()
        print("password_updated")


if __name__ == "__main__":
    asyncio.run(main())

