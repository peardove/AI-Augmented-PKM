# Backend（FastAPI + MySQL 异步）

## 1) 准备

- 本机已安装 Python 3.10+
- 本机 MySQL 8.0 已启动，并创建数据库 `pkm_db`

把 `.env.example` 复制为 `.env`，按你本机账号密码修改：

- `DATABASE_URL="mysql+aiomysql://root:123456@127.0.0.1:3306/pkm_db"`

## 2) 安装与启动

在 `backend/` 目录执行：

```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## 3) 验证

- `GET /api/health` → `{"ok": true}`
- `GET /api/db/ping` → `{"ok": true, "db": "mysql"}`

