<h1 align="center">ContextBridge</h1>

<p align="center">
  <strong>消除 AI 上下文债务 — 从代码库中提取隐性知识、构建语义代码图谱、编译 Agent 技能</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg?style=for-the-badge" alt="MIT License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11+-green.svg?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+"></a>
</p>

<p align="center">
  <a href="#快速上手">快速上手</a> · <a href="#工作原理">工作原理</a> · <a href="#命令列表">命令列表</a> · <a href="#mcp-集成">MCP 集成</a> · <a href="README.md">English</a>
</p>

---

## 问题：AI 上下文债务

AI 编码工具以人类 8 倍的速度生成代码。瓶颈已经从**写代码**变成了**理解代码**。

每个代码库都背负着巨大的**上下文债务**——那些不成文的规则、隐含的约定、团队知识，资深开发者了如指掌但 AI Agent 看不见：

- "处理退款时要查三张表，不是一张" —— 埋在代码注释中的关键业务规则
- "Controller 层绝对不能直接调 Repository" —— 只在 Code Review 中靠人把关的架构约束
- "所有时间字段用 UTC，除了账单模块" —— 人人都知道但文档没写的例外
- "这个函数看似简单，但必须在 `init_cache()` 之后调用" —— 隐藏的依赖关系

AI Agent 生成错误代码的原因是缺少这些上下文。**ContextBridge 提取上下文、索引化、通过 MCP 协议喂给 AI Agent。**

---

## ContextBridge 做什么

```
你的代码库                       ContextBridge                    AI Agent
───────────                    ──────────────                   ──────────
                                ┌─────────────┐
  .py .js .ts .go .rs          │ 代码解析器    │
  .java .cpp .swift            │ (tree-sitter  │   知识
  .kt .scala .rb .php          │  20+ 语言)   │── 图谱 ────┐
  .sh .yaml .toml              └─────────────┘              │
       │                                                    │
       ▼                        ┌──────────────┐             │    ┌──────────────┐
  注释与                        │上下文提取器   │  业务       │    │ Claude Code  │
  文档字符串 ─────────────────▶│  (5 种策略)  │── 规则 ───┤    │ Codex        │
  配置文件                      └──────────────┘             │    │ Cursor       │
       │                                                    ├───▶│ Copilot      │
       ▼                        ┌──────────────┐             │    │ Aider        │
  架构                          │ 技能编译器    │  Agent     │    └──────────────┘
  模式 ───────────────────────▶│  (4 个默认)  │── 技能 ───┘
                                └──────────────┘         MCP
```

---

## 快速上手

```bash
# 安装 ContextBridge
pip install contextbridge

# 在项目中初始化
contextbridge init

# 索引代码库（解析符号、提取规则、构建图谱）
contextbridge index

# 提取隐性业务规则
contextbridge extract

# 分析上下文债务
contextbridge analyze

# 启动 MCP 服务器供 AI Agent 集成
contextbridge serve

# 将上下文编译为可运行的 Agent 技能
contextbridge skill compile
```

`contextbridge serve` 启动后，添加到任何兼容 MCP 的 Agent：

```json
{
  "mcpServers": {
    "contextbridge": {
      "command": "contextbridge",
      "args": ["serve"]
    }
  }
}
```

---

## 工作原理

### 1. 代码解析 (`core/parser.py`) — "逐行读懂代码"

ContextBridge 使用 **tree-sitter** 对 20+ 种语言进行精确 AST 解析（Python、JavaScript、TypeScript、Go、Rust、Java、C/C++、C#、Swift、Kotlin、Scala 等），提取：

- **符号**：函数、类、方法、接口、枚举、结构体、特性
- **关系**：谁调用谁、谁继承谁、谁导入谁
- **元数据**：签名、文档字符串、装饰器、可见性、导出状态

tree-sitter 语法不可用时自动降级为正则启发式解析。

### 2. 上下文提取 (`core/extractor.py`) — "发现不成文的规则"

五种提取策略捕获隐性知识：

| 策略 | 捕获内容 | 示例 |
|------|---------|------|
| **注释扫描** | `MUST`、`IMPORTANT`、`WARNING`、`FIXME` 等标记 | "MUST 在处理前校验用户角色" |
| **业务模式** | 领域专用正则模式 | "退款……三张表"、"发货……30 天" |
| **装饰器分析** | `@transactional`、`@retry`、`@cache` | 识别事务边界 |
| **校验规则** | 长度/范围/必填/唯一约束 | "最大长度 255"、"必填字段" |
| **命名规范** | 前缀/后缀模式 | `test_` 前缀、`I` 接口前缀 |

同时扫描 YAML/JSON/TOML 配置文件中的敏感密钥和安全问题。

### 3. 知识图谱 (`core/graph.py`) — "串联一切"

基于 SQLite FTS5 全文检索的语义图谱：

- 带关系的符号索引（调用、导入、继承、实现）
- 带严重级别的业务规则数据库（critical → info）
- 层级依赖规则的架构约束
- 含可执行建议的上下文债务评分

### 4. 技能编译 (`skills/compiler.py`) — "教会 Agent"

将知识图谱实体编译为可移植的 Agent 技能，兼容 Claude Code、Codex、Cursor 及 7+ 其他 Agent 平台。内置 4 个默认技能模板：

- **business-rule-check**：依据业务规则校验代码变更
- **architecture-consistency**：强制执行层级模式和依赖方向
- **code-review**：利用项目知识的上下文感知代码评审
- **knowledge-freshness**：监控并防止文档/知识腐化

### 5. 质量门禁 (`agents/gate.py`) — "合并前验证"

多层 AI 代码质量检查，对生成代码进行以下校验：

1. **业务规则** — 是否遵守领域逻辑？
2. **架构** — 是否遵循层级模式？
3. **命名** — 新符号是否一致？
4. **安全** — 硬编码密钥、SQL 注入、不安全反序列化
5. **常见 AI 错误** — 未处理的 TODO、裸 except、调试 print 语句

每个检查项返回 pass/warn/fail 状态 — 直接接入 CI 流程。

---

## 命令列表

```
contextbridge init          在当前目录初始化 .contextbridge/
contextbridge index         解析源文件并构建知识图谱
contextbridge extract       提取业务规则和架构约束
contextbridge analyze       运行上下文债务分析（0-100 分）
contextbridge serve         在 9123 端口启动 MCP 服务器
contextbridge skill compile 从知识图谱生成 Agent 技能
contextbridge skill list    列出已安装技能
contextbridge skill install 从 .cbridge 包安装技能
contextbridge gate <file>   对文件或代码片段运行质量门禁
contextbridge watch         文件变更时自动同步知识图谱
contextbridge stats         显示知识图谱统计
```

---

## MCP 集成

ContextBridge 暴露 8 个 MCP 工具供 AI Agent 发现和调用：

| 工具 | 说明 |
|------|------|
| `contextbridge.search_symbols` | 全文搜索函数、类、方法 |
| `contextbridge.get_call_graph` | 追踪调用关系（调用者/被调用者，可配置深度） |
| `contextbridge.get_business_rules` | 按严重级别过滤检索规则 |
| `contextbridge.analyze_context` | 运行综合上下文债务分析 |
| `contextbridge.list_skills` | 列出所有已安装的 Agent 技能 |
| `contextbridge.execute_skill` | 传入数据执行技能 |
| `contextbridge.quality_gate` | 根据业务规则和架构检查代码 |
| `contextbridge.stats` | 知识图谱统计信息 |

---

## 上下文债务评分

`contextbridge analyze` 生成 0–100 分的 ContextScore，附带字母等级：

| 分数 | 等级 | 含义 |
|------|------|------|
| 95+ | A+ | 优秀 — AI Agent 拥有完整上下文 |
| 85–94 | A/B+ | 良好 — 存在少量文档缺口 |
| 70–84 | B/B-/C+ | 中等 — 缺少规则和约定 |
| 50–69 | C/D | 较差 — 显著的上下文债务 |
| <50 | F | 严重 — AI Agent 基本靠猜 |

分析器评估：文档覆盖率、业务规则提取、架构清晰度、测试覆盖率、时效性。

---

## 项目结构

```
contextbridge/
├── src/contextbridge/          # 主包
│   ├── core/                   # 核心引擎
│   │   ├── graph.py            # 知识图谱（SQLite FTS5）
│   │   ├── parser.py           # 多语言代码解析器（tree-sitter）
│   │   ├── extractor.py        # 业务规则和约束提取器
│   │   └── analyzer.py         # 上下文债务分析器
│   ├── agents/                 # Agent 集成
│   │   ├── mcp_server.py       # MCP 协议服务器（8 个工具）
│   │   ├── gate.py             # AI 代码质量门禁
│   │   └── planner.py          # 上下文感知任务规划器
│   ├── skills/                 # 技能系统
│   │   ├── compiler.py         # 知识图谱 → Agent 技能
│   │   ├── registry.py         # 技能发现和版本管理
│   │   └── runtime.py          # 沙箱化技能执行
│   ├── storage/                # 文件系统集成
│   │   └── watcher.py          # 文件变更自动同步
│   └── cli/                    # 命令行接口
│       └── cli.py              # 9 个命令
├── skills/                     # 内置 Agent 技能
│   ├── business-rule-check/    # skill.yaml + prompt.md
│   ├── architecture-consistency/
│   ├── code-review/
│   └── knowledge-freshness/
├── tests/                      # 测试套件
├── pyproject.toml
└── LICENSE
```

---

## 支持语言（Tree-Sitter 解析）

Python、JavaScript、TypeScript、Go、Rust、Java、C、C++、C#、PHP、Ruby、Swift、Kotlin、Scala、Lua、SQL、Bash、YAML、JSON、TOML、Markdown、CSS、SCSS、HTML、Vue、Svelte — 所有其他语言均提供正则降级解析。

---

## 依赖

- **Python** >= 3.11
- **tree-sitter** — 多语言 AST 解析（20+ 语法按需加载）
- **YAML** / **JSON** — 配置和清单解析
- **SQLite**（标准库）— 知识图谱存储，FTS5 全文检索
- **Typer** — CLI 框架
- **Rich** — 终端输出美化

---

## 常见问题

<details>
<summary><strong>ContextBridge 会修改我的代码吗？</strong></summary>

不会。ContextBridge 默认**只读**。它解析、索引、分析你的代码——从不修改源文件。质量门禁（`gate` 命令）只报告问题，不会自动修复。
</details>

<details>
<summary><strong>和 GitHub Copilot 的工作区索引有什么不同？</strong></summary>

Copilot 为代码补全索引——有哪些函数及其签名。ContextBridge 为**理解**索引——为什么需要这些函数、它们编码了什么业务规则、它们之间如何关联。它提取的是决定代码**正确性**而非**补全**的隐性知识。
</details>

<details>
<summary><strong>什么是"上下文债务评分"？</strong></summary>

它是一个量化指标，衡量 AI Agent 能在多大程度上理解你的代码库。低分意味着 AI 缺少关键上下文，容易出错。每一个扣分项都附带具体的、可操作的改进建议。
</details>

<details>
<summary><strong>可以不用 MCP 使用 ContextBridge 吗？</strong></summary>

可以。CLI 工具（`contextbridge extract`、`contextbridge analyze` 等）可以独立使用。MCP 集成是可选的——它是你把提取的上下文喂给 AI 编码 Agent 的方式。
</details>

---

## 开源协议

MIT — 详见 [LICENSE](LICENSE)。

---

<p align="center">
  <sub>让 AI Agent 理解你的代码，而不只是补全它</sub>
</p>
