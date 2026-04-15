
---

# 

## 1. 项目愿景与架构战略 (Project Vision & Strategy)

本项目旨在开发一款**“笔记领域的 Cursor”**，深度融合传统富文本编辑器的流畅体验与大语言模型（LLM）Agent。

- **完整蓝图 (Long-term Vision)：** 最终形态将包含 Obsidian 风格的“双向链接”知识图谱、基于 RAG 的全局知识库检索、以及支持“学习/日记”双模式的情感伴写智能体。
    
- **7 天极限 MVP 策略 (Agile MVP Scope)：** 鉴于极紧迫的开发周期，初期采用敏捷开发模式，**冻结一切非核心的复杂算法（RAG、双链图谱），只攻坚最核心的三大件：目录树、Markdown 编辑器、Agent 上下文流式对话。**
    
- **架构扩展性声明：** MVP 阶段为追求效率，将暂时硬编码单用户（`user_id = 1`）并舍弃复杂鉴权与缓存中间件。但**底层数据表设计与 API 路由划分必须保留标准接口**，确保后期随时可无缝接入 JWT 注册登录模块与云端部署方案。
    

## 2. UI/UX 界面布局设计 (Interface Layout)

采用经典的三段式可调节布局，优先保证暗色模式（Dark Mode）的视觉科技感：

- **左侧面板 (Explorer)：**
    
    - 静态/动态文件目录树：展示数据库中的笔记列表。
        
- **中间工作区 (Editor Workspace - 核心)：**
    
    - 接入成熟的 Vditor 渲染 Markdown。
        
    - MVP 阶段仅支持纯文本与基础 MD 语法，不支持本地图片上传（支持网络 URL 图片）。
        
- **右侧面板 (Agent Sidebar - 核心)：**
    
    - AI 智能体对话框。
        
    - **核心体验：** 对话必须采用 SSE（Server-Sent Events）流式打字机效果。AI 的上下文限定为“当前编辑器内的全部文本”+“用户的最新提问”。
        

## 3. 功能模块拆分 (Scope Management)

### 3.1 本周 MVP 必做模块 (MVP 1.0)

- **基础文件系统：** 笔记的创建、读取、更新、保存（CRUD）。
    
- **沉浸式编辑：** Markdown 实时渲染。
    
- **Agent 伴写对话：** 用户在右侧提问（如“帮我总结左边的笔记”），AI 读取当前编辑器内容并流式作答。
    

### 3.2 延期迭代模块 (Future Work - 暂不开发)

- **RAG 全局检索：** 向量数据库接入。
    
- **双向链接与图谱可视化：** `[[链接]]` 解析与 ECharts 关系图。
    
- **日记模式与长期记忆：** 定时生成用户画像 JSON。
    
- **完整用户系统：** JWT 登录、注册、找回密码。
    

## 4. 技术栈选型与约束 (Technology Stack)

为了确保 7 天内稳定落地，严格执行以下“做减法”的技术栈：

### 4.1 前端 (Frontend)

- **核心框架：** Vite + Vue.js 3 (`<script setup>` 组合式 API)。单页应用，暂不需要 Vue Router。
    
- **样式与组件：** Tailwind CSS（原子化快速排版）。
    
- **编辑器：** **Vditor**（成熟稳定，开箱即用）。
    

### 4.2 后端 (Backend)

- **核心框架：** Python 3 + FastAPI (提供高性能异步接口，完美支持 SSE 流式输出)。
    
- **大模型接入：** DeepSeek API（兼容 OpenAI SDK 格式，性价比与逻辑能力强）。
    

### 4.3 数据库与存储 (Database)

- **主数据库：** 严格使用本地现有环境的 **MySQL 8.0** + SQLAlchemy ORM，**异步访问**（驱动选用 `aiomysql` 或 `asyncmy`，与 FastAPI 一致）。
    
- **缓存与向量：** MVP 阶段**不使用** Redis 和 PostgreSQL/pgvector。AI 对话历史暂存在前端组件状态或后端内存中。
    

## 5. 数据库设计 (Database Schema)

> 设计说明：为了给未来的 JWT 登录和双向链接留出余地，ER 图保留了完整结构。但**本周写代码建表时，只创建 `USER` 和 `NOTE` 两张表的最基础字段。**
>
> **物理表名（MVP 冻结）：** 与 ER 概念对应的两张表在 MySQL 中固定命名为 **`users`**、**`notes`**（小写复数）。`cursorrules` 中出现的 `user_notes` 仅为命名风格示例，**不作为本项目的实际表名**。

代码段

```
erDiagram 
    USER ||--o{ NOTE : "owns (拥有)"
    USER {
        int user_id PK
        string username
        string password_hash "MVP 阶段可留空或随便填"
        datetime created_at
    }

    NOTE ||--o{ NOTE_LINK : "Future: 引用来源"
    NOTE ||--o{ NOTE_LINK : "Future: 被引用目标"
    NOTE {
        int note_id PK
        int user_id FK "MVP 阶段全部硬编码为 1"
        string title
        text content_md "Markdown 正文"
        datetime updated_at
    }

    NOTE_LINK {
        int link_id PK
        int source_note_id FK
        int target_note_id FK
        datetime created_at
    }
```

## 6. API 端点规划 (MVP API Endpoints)

> 备注：所有涉及到鉴权的接口，目前全部在后端强行拦截并分配给 `user_id = 1`。

### 6.1 基础文件系统 (Notes CRUD)

- `GET /api/notes` - 获取当前用户的所有笔记列表
    
- `POST /api/notes` - 创建空笔记或新笔记
    
- `GET /api/notes/{id}` - 获取单篇笔记正文内容
    
- `PUT /api/notes/{id}` - 覆盖更新笔记内容
    
- `DELETE /api/notes/{id}` - 删除单篇笔记（Layer 2 必做，与 CRUD 字面一致）
    

### 6.2 Agent 交互接口 (AI & Agent)

- `POST /api/agent/chat` - Agent 对话核心接口。
    
    - **入参：** `{"messages": [...], "current_note_content": "当前编辑器里的文字"}`
        
    - **出参：** 必须使用 SSE 流式返回 (Streaming response)。
        

## 7. 环境配置清单 (.env.example)

代码段

```
# 数据库配置 (本地 MySQL 8.0，异步驱动 aiomysql；亦可选用 asyncmy，见 cursorrules)
# 格式: mysql+aiomysql://用户名:密码@主机地址:端口/数据库名
DATABASE_URL="mysql+aiomysql://root:123456@127.0.0.1:3306/pkm_db"

# 大模型 API 配置 (DeepSeek)
LLM_API_KEY="your_deepseek_api_key_here"
LLM_BASE_URL="https://api.deepseek.com/v1"

# 以下为后续迭代预留的拓展位，本周可无视：
# REDIS_URL=""
# SECRET_KEY=""
```
