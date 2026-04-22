# AI-Augmented PKM（智能知识管理与伴写系统）

一个面向课程项目的 AI 笔记系统 MVP，支持 Markdown 编辑、流式 AI 对话、双向链接、关系图谱和本地 RAG 推荐。

## 项目亮点

- 双数据库架构：`MySQL` 负责业务数据，`PostgreSQL + pgvector` 负责向量检索。
- 本地 RAG：集成 `BAAI/bge-small-zh-v1.5`，支持离线向量化与 Top-K 相似推荐。
- 流式 AI 交互：基于 `SSE` 实现打字机式回复，支持多会话与自动会话命名。
- 富文本体验：接入 `Vditor`，支持编辑/分屏/预览与亮暗主题。
- 知识关联：支持 `[[双向链接]]` 与关系图谱可视化（ECharts）。
- 最小账号体系：注册、登录、改密、改昵称、用户隔离数据。

## 技术栈

- 前端：`Vue 3`、`Vite`、`Tailwind CSS`、`Vditor`、`ECharts`
- 后端：`FastAPI`、`SQLAlchemy(async)`、`Uvicorn`
- 数据库：`MySQL 8`、`PostgreSQL 16 + pgvector`
- AI：`DeepSeek(OpenAI 兼容接口)`、`Sentence-Transformers`

## 系统架构（简述）

1. 前端三栏 UI：左侧笔记目录 / 中间编辑器 / 右侧 AI 助手。  
2. 后端 API 负责认证、笔记 CRUD、对话流式响应、校对、伴写、RAG。  
3. MySQL 存业务主数据（用户、笔记、会话、链接）。  
4. PostgreSQL 存向量分块并执行相似度检索。  
5. 本地 Embedding 模型优先走本地绝对路径，避免联网不稳定。  

## 功能清单（MVP）

- 笔记：新建、编辑、删除、保存、Markdown 渲染
- AI：流式对话、模式切换（对话/伴写 + 学习/日记）
- 校对：错别字检测、病句检测（定位/忽略/修改）
- 伴写：AI 生成内容追加正文，并支持保留/回滚确认
- 关联：`[[标题]]` 双向链接、关系图谱展示、RAG 推荐相关文章
- 账号：注册、登录、改密、改昵称、退出登录

## 快速启动（Windows）

### 0) 前置准备

- 安装并启动 `MySQL 8`
- 安装并启动 `PostgreSQL 16`，并在目标库启用 `pgvector`
- Python 3.10+、Node.js 18+

### 1) 后端配置

在 `backend/.env` 中填写关键配置（可参考 `backend/.env.example`）：

- `DATABASE_URL`：MySQL 连接串
- `PG_ENABLE` / `PG_DATABASE_URL`：PostgreSQL 配置
- `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL`
- `LOCAL_EMBEDDING_MODEL`（或推荐直接配置）
- `LOCAL_EMBEDDING_MODEL_PATH`（本地绝对路径，离线更稳）

### 2) 安装依赖

后端：

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

前端：

```bash
cd frontend
npm install
```

### 3) 一键启动

项目根目录执行：

```bash
start_all.bat
```

默认地址：

- 前端：<http://localhost:5173>
- 后端：<http://127.0.0.1:8001>
- API 文档：<http://127.0.0.1:8001/docs>

## 目录结构（核心）

```text
.
├─ frontend/                  # Vue3 前端
│  └─ src/App.vue             # 主界面与交互逻辑
├─ backend/                   # FastAPI 后端
│  ├─ app/main.py             # API 入口与主要业务逻辑
│  ├─ app/db.py               # MySQL ORM 模型
│  └─ app/pg_db.py            # PostgreSQL + pgvector 模型
├─ 文档集合/                   # 项目日志与会议纪要
├─ start_backend.bat          # 启动后端
└─ start_all.bat              # 同时启动前后端
```

## 演示建议（招聘会/答辩）

- 准备 2 段 15 秒短视频：  
  1) 编辑 + AI 流式对话  
  2) RAG 推荐 + 双向链接/关系图谱  
- 现场优先“30 秒讲清架构与亮点”，不要临场从零启动所有服务。  

## 已知事项

- 首次本地 Embedding 加载可能较慢，建议提前完成模型缓存。
- 若出现 `GET / 404`，通常是访问了后端根路径；请通过前端地址访问系统。

## 后续规划

- Docker 容器化（前后端 + 双数据库）  
- 云端部署（公网访问 + 域名）  
- 全局记忆/用户画像（答辩增强项）  

## 面试/答辩材料

- 更新日志：`CHANGELOG.md`
- 课程报告（简版可提交）：`文档集合/课程设计报告（简版可提交）.md`
- 面试官速览：`文档集合/面试官速览-项目亮点与更新.md`

---

如果这个项目对你有帮助，欢迎点个 Star。  
也欢迎 issue/PR 交流实现细节。
