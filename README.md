# DeepResearch — 智能深度调研 Agent 系统

DeepResearch 是一个端到端的智能调研助手，能够将用户提出的一个宽泛问题，自动转化为结构化的研究计划、执行多轮并行搜索、识别信息缺口并迭代补全，最终生成一份带有来源引用的专业研究报告。

<img src="./app.png" title="DeepResearch 应用界面" alt="DeepResearch 应用界面" width="90%">

---

## 解决的问题

在数据分析、市场调研、舆情监测等场景中，完成一份有深度的研究报告通常需要人工经历以下步骤：

1. **需求拆解**：将模糊的问题转化为可执行的搜索方向
2. **多维度搜索**：从多个信源搜集相关信息
3. **信息整合**：筛选、去重、归纳
4. **知识缺口识别**：发现信息盲区并补搜
5. **报告撰写**：将材料组织为结构化的产出

这些步骤重复、耗时，且高度依赖个人的经验和判断力。DeepResearch 的目标是将这一整套工作流自动化——用户只需要提出一个问题，系统就能以 Agent 的形式自主完成剩余的所有调研工作。

---

## 系统架构

### 整体流程

```
用户提问
  │
  ▼
【计划生成】→ 基于多维模板解构需求，与用户交互确认
  │
  ▼
【查询生成】→ 拆解为多个独立搜索主题
  │
  ▼
【并行搜索】→ 同时对多个方向执行 Web 搜索
  │
  ▼
【反思评估】→ 分析已采集信息，判断是否充足
  │
  ├─ 充足 → 【最终报告】→ 撰写研究报告并输出
  │
  └─ 不充足 → 生成补搜查询 → 【并行搜索】循环
```

### 核心工作流

整个系统围绕 **Plan → Execute → Reflect → Iterate** 的循环构建，包含五个关键阶段：

| 阶段 | 节点 | 职责 |
|---|---|---|
| 1. 需求澄清 | `generate_plan` → `evaluate_plan` | 将模糊需求映射到"分析对象、策略维度、风险研判、信息边界、输出格式"五个维度，通过人机交互确认研究计划 |
| 2. 查询拆解 | `generate_query` | 将经确认的研究计划拆解为多个独立、正交的搜索查询 |
| 3. 并行采集 | `web_search`（多实例并行） | 使用 LangGraph `Send` API 将每条查询分发到独立的搜索节点，实现并行 Web 搜索 |
| 4. 反思评估 | `critique` → `route_evaluate` | 分析已采集信息的充分性；若不足，生成后续查询继续搜索；若充足，进入最终报告阶段 |
| 5. 报告生成 | `final_answer` | 整合所有采集信息，生成带来源引用的结构化研究报告 |

### 技术结构

```
├── backend/                    # Agent 后端
│   ├── src/
│   │   ├── main.py             # FastAPI 应用入口
│   │   └── agent/
│   │       ├── graph.py        # LangGraph 状态图定义（节点、边、路由）
│   │       ├── state.py        # 图状态类型定义（OverallState / ReflectionState 等）
│   │       ├── configuration.py # 模型与运行参数配置
│   │       ├── base_agent.py   # 基础 Agent 类 + 速率限制器 + WebSearchAgent
│   │       ├── tools_and_schemas.py # Pydantic 结构化输出 schema
│   │       ├── prompts.py      # 各阶段的 System Prompt
│   │       ├── utils.py        # 工具函数（消息解析、URL 映射等）
│   │       ├── post.py         # 文本后处理（代码块提取等）
│   │       ├── logger.py       # 日志系统（loguru，按日轮转）
│   │       └── llm/llm.py      # 多模型 LLM 封装（OpenAI 兼容接口）
│   ├── test/                   # 测试
│   └── pyproject.toml          # 项目依赖与 lint 配置
│
├── frontend/                   # React 19 前端
│   └── src/
│       ├── App.tsx             # 主应用（LangGraph SDK 流式接入 + 状态管理）
│       └── components/
│           ├── ChatMessagesView.tsx   # 聊天消息渲染（Markdown + 活动时间线）
│           ├── ActivityTimeline.tsx   # 研究进度实时展示
│           ├── WelcomeScreen.tsx      # 初始输入界面
│           ├── InputForm.tsx          # 输入控件（模型选择 + 研究深度调节）
│           └── ui/                    # Radix UI + Tailwind 基础组件
```

---

## 关键设计决策

### Agent 编排引擎：LangGraph StateGraph

采用 LangGraph 的有向图模型来编排多步骤 Agent 流程，而不是简单的链式调用。这带来了几个实际收益：

- **条件路由**：`route_evaluate` 根据反思结果动态决定继续搜索还是输出报告
- **并行 Fan-out**：通过 `Send` API 将多条搜索查询分发到独立的 `web_search` 节点并行执行
- **状态持久化**：`OverallState` 统一管理所有节点间的数据传递，支持 `add_messages` 等高效 reducer

### 速率控制与容错

实现了线程安全的令牌桶速率限制器（`RateLimiter`），在调用外部搜索 API 前主动控制请求频率，避免触发 429 限流。同时内置了多层重试机制：

- 429 错误：递增等待时间（5s / 10s / 15s）后重试
- 其他错误：简短等待后重试，最多 3 次

### 结构化 Prompt 工程

每个 Agent 节点都有独立的 System Prompt，通过模板变量注入上下文（当前日期、研究主题、已采集信息等）。关键节点的输出通过 Pydantic schema 约束（`SearchQueryList`、`Reflection`、`PlanReflection`），提高解析稳定性。

### 可配置的研究深度

前端提供 "Low / Medium / High" 三档研究深度，对应不同的搜索查询数量和迭代次数：

| 档位 | 初始查询数 | 最大迭代次数 |
|---|---|---|
| Low | 1 | 1 |
| Medium | 3 | 3 |
| High | 5 | 10 |

模型本身也支持在运行时切换（Qwen-Flash / Qwen-Plus / Qwen-Max），不同阶段（查询生成、反思评估、最终报告）可指定不同的模型。

---

## 快速开始

### 前置条件

- Python 3.11+
- Node.js 18+ + npm
- API Key（支持 OpenAI 兼容接口，示例使用[阿里云百炼](https://bailian.console.aliyun.com/)）

### 安装与运行

```bash
# 1. 配置环境变量
cd backend
cp .env.example .env
# 编辑 .env，填入你的 API Key 和搜索工具 ID

# 2. 安装后端依赖
pip install -e .

# 3. 启动后端服务（默认端口 2024）
langgraph dev --no-browser --allow-blocking

# 4. 新终端，安装并启动前端（默认端口 5173）
cd frontend
npm install
npm run dev
```

Windows 用户也可以直接双击 `run_backend.bat` 和 `run_fontend.bat` 分别启动后端和前端。

### 示例问题

- "DeepSeek 成立 Harness 团队对标 Claude Code，如何评价这一战略方向？"
- "规范驱动开发 SDD 和 AGENTS.md 的关系是什么？"
- "对比分析当前主流 AI 编程工具（Claude Code、Codex、Cursor、Trae 等），给出详细报告"
- "制作一份荔枝产品电商行业市场洞察报告"

---

## 项目目标

DeepResearch 不是一个通用聊天机器人，而是一个专注于**深度调研场景的专用 Agent 系统**。它的核心价值在于：

- **替代人工调研流程中重复、耗时的信息搜集与整合环节**
- **保证研究过程的可追溯性**（每一轮搜索的查询、来源、反思理由均可回溯）
- **通过迭代式反思机制提升信息完备度**，减少"搜一次就出报告"的信息盲区
