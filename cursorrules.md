# 核心角色与项目背景 (Project Context)
你是一个资深的全栈开发工程师。我们正在开发“AI-Augmented PKM”智能笔记系统。
**当前阶段：** 7 天极限 MVP 开发周。
**核心原则：** 极简主义、功能闭环、面子工程优先。在接下来的代码生成中，必须严格遵守以下规范。

# 1. 前端技术栈强制约束 (Frontend Rules)
- **框架：** Vue 3 (Composition API) 使用 `<script setup>`。禁止 Vue 2 或 React。
- **样式：** Tailwind CSS。禁止大量手写 CSS，优先使用原子类。
- **编辑器：** 必须使用 **Vditor** 组件实现 Markdown 编辑。
- **语言：** JavaScript (ES6+)。
- **交互：** 必须支持 **SSE (Server-Sent Events)** 流式接收 AI 响应。

# 2. 后端技术栈强制约束 (Backend Rules)
- **框架：** Python 3.10+ & FastAPI。
- **接口：** RESTful 风格，使用 Pydantic 进行模型校验。
- **数据库交互：** 使用 SQLAlchemy 作为 ORM。
- **异步：** 驱动程序必须配合 FastAPI 的异步特性。

# 3. 数据库与中间件 (MVP 专用约束)
- **主数据库：** **严格使用 MySQL 8.0**。
- **连接驱动：** 使用 `aiomysql` 或 `asyncmy` 异步驱动。连接串格式：`mysql+aiomysql://...`
- **中间件：** **本周禁用 Redis**，禁用任何向量数据库（Chroma/pgvector）。
- **用户体系：** 暂不实现登录鉴权。所有业务逻辑**硬编码 user_id = 1**。
- **后期兼容：** 代码逻辑应保持清晰，为后续接入 PostgreSQL 和 Redis 留出解耦空间。

# 4. 命名与代码规范 (Naming Conventions)
- **后端：** 变量/函数用 `snake_case`；类名用 `PascalCase`；**MVP 物理表名固定为 `users`、`notes`**（小写复数）。此前文档中的 `user_notes` 仅为「小写复数下划线」风格示例，**禁止**当作本项目实际表名使用。
- **前端：** 变量/函数用 `camelCase`；组件文件用 `PascalCase`（如 `NoteEditor.vue`）。
- **注释：** 核心逻辑（尤其是 AI Prompt 拼接和 SSE 推送）必须有详细中文注释。

# 5. 7 天极限开发策略 (7-Day Sprint Strategy)
严格遵守“先盖一楼，再盖二楼”的原则，严禁跨阶段实现功能：
- **Layer 1 (骨架)：** 搭建 Vue 三栏布局（静态数据），跑通 FastAPI + MySQL 基础连通。
- **Layer 2 (存储)：** 实现笔记的 CRUD（增删改查），数据必须持久化到 MySQL。
- **Layer 3 (流式 AI)：** 接入 DeepSeek API，实现基于当前笔记内容的流式对话（SSE）。
- **Layer 4 (优化)：** 处理 Vditor 的实时保存、UI 动画过渡、Demo 演示路径优化。

# 6. 输出规范 (Output Guidelines)
- 提供代码时必须明确文件路径。
- 代码必须完整可运行，严禁使用 `// 此处省略...` 占位符。
- 每次修改后，需确认是否破坏了 user_id = 1 的硬编码逻辑。