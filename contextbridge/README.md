<h1 align="center">ContextBridge</h1>

<p align="center">
  <strong>Bridge the AI context debt gap — extract implicit knowledge, build semantic code graphs, and compile agent skills from your codebase</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg?style=for-the-badge" alt="MIT License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11+-green.svg?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick Start</a> · <a href="#how-it-works">How It Works</a> · <a href="#commands">Commands</a> · <a href="#mcp-integration">MCP Integration</a> · <a href="README_CN.md">中文文档</a>
</p>

---

## The Problem: AI Context Debt

AI coding tools generate code at 8x human speed. The bottleneck has shifted from **writing** to **understanding**.

Every codebase carries massive **context debt** — unwritten rules, implicit conventions, tribal knowledge that senior developers carry in their heads but AI agents can't see:

- "When processing refunds, check three tables, not one" — a critical business rule buried in a code comment
- "Controllers must never call repositories directly" — an architecture constraint enforced only in code review
- "All datetime fields use UTC, except billing" — an exception everyone knows but no doc records
- "This function looks simple but must be called after `init_cache()`" — a hidden dependency

AI agents generate incorrect code because they don't have this context. **ContextBridge extracts it, indexes it, and delivers it to AI agents through MCP.**

---

## What ContextBridge Does

```
Your Codebase                    ContextBridge                    AI Agents
─────────────                    ─────────────                    ──────────
                                  ┌─────────────┐
  .py .js .ts .go .rs            │ CodeParser   │
  .java .cpp .swift              │ (tree-sitter │    Knowledge
  .kt .scala .rb .php           │  20+ langs) │──── Graph ────┐
  .sh .yaml .toml               └─────────────┘               │
       │                                                      │
       ▼                         ┌──────────────┐              │    ┌──────────────┐
  Comments &                     │ContextExtractor│   Business │    │ Claude Code  │
  Docstrings ──────────────────▶│  (5 strategies)│── Rules ──┤    │ Codex        │
  Configs                        └──────────────┘              ├───▶│ Cursor       │
       │                                                      │    │ Copilot      │
       ▼                         ┌──────────────┐              │    │ Aider        │
  Architecture                   │ SkillCompiler │   Agent    │    └──────────────┘
  Patterns ─────────────────────▶│  (4 default) │── Skills ──┘
                                  └──────────────┘         MCP
```

---

## Quick Start

```bash
# Install ContextBridge
pip install contextbridge

# Initialize in your project
contextbridge init

# Index your codebase (parse symbols, extract rules, build graph)
contextbridge index

# Extract implicit business rules
contextbridge extract

# Analyze context debt
contextbridge analyze

# Start MCP server for AI agent integration
contextbridge serve

# Compile context into runnable Agent Skills
contextbridge skill compile
```

After `contextbridge serve`, add to any MCP-compatible agent:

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

## How It Works

### 1. Code Parsing (`core/parser.py`) — "Read Every Line"

ContextBridge uses **tree-sitter** for precise AST parsing across 20+ languages (Python, JavaScript, TypeScript, Go, Rust, Java, C/C++, C#, Swift, Kotlin, Scala, and more). It extracts:

- **Symbols**: functions, classes, methods, interfaces, enums, structs, traits
- **Relationships**: who calls whom, who inherits from whom, who imports what
- **Metadata**: signatures, docstrings, decorators, visibility, export status

Falls back to regex-based heuristics when tree-sitter grammars are unavailable.

### 2. Context Extraction (`core/extractor.py`) — "Find the Unwritten Rules"

Five extraction strategies capture implicit knowledge:

| Strategy | What It Finds | Example |
|----------|--------------|---------|
| **Comment scanning** | `MUST`, `IMPORTANT`, `WARNING`, `FIXME` markers | "MUST validate user role before proceeding" |
| **Business patterns** | Domain-specific regex patterns | "refund...three tables", "ship...30 days" |
| **Decorator analysis** | `@transactional`, `@retry`, `@cache`, `@validate` | Indicates transactional boundaries |
| **Validation rules** | Length/range/required/unique constraints | "max length 255", "field required" |
| **Naming conventions** | Prefix/suffix patterns | `test_` prefix, `I` interface prefix, `_` private |

Also scans YAML/JSON/TOML config files for sensitive keys and security concerns.

### 3. Knowledge Graph (`core/graph.py`) — "Connect Everything"

A SQLite-backed semantic graph with FTS5 full-text search:

- Symbol index with relationships (calls, imports, inherits, implements)
- Business rules database with severity levels (critical → info)
- Architecture constraints with layer dependency rules
- Context debt scoring with actionable recommendations

### 4. Skill Compilation (`skills/compiler.py`) — "Teach the Agent"

Compiles knowledge graph entities into portable Agent Skills compatible with Claude Code, Codex, Cursor, and 7+ other agent platforms. Ships with 4 built-in skill templates:

- **business-rule-check**: Validates code changes against extracted business rules
- **architecture-consistency**: Enforces layer patterns and dependency direction
- **code-review**: Context-aware code reviews using project knowledge
- **knowledge-freshness**: Monitors and prevents documentation/knowledge rot

### 5. Quality Gate (`agents/gate.py`) — "Verify Before Merge"

A multi-layered AI code quality gate that checks generated code against:

1. **Business rules** — does it respect domain logic?
2. **Architecture** — does it follow layer patterns?
3. **Naming** — are new symbols consistent?
4. **Security** — hardcoded secrets, SQL injection, unsafe deserialization
5. **Common AI mistakes** — unresolved TODOs, bare excepts, debug prints

The gate returns pass/warn/fail status per check — CI-ready.

---

## Commands

```
contextbridge init          Initialize .contextbridge/ in current directory
contextbridge index         Parse source files and build knowledge graph
contextbridge extract       Extract business rules and architecture constraints
contextbridge analyze       Run context debt analysis (0-100 score)
contextbridge serve         Start MCP server on port 9123
contextbridge skill compile Generate Agent Skills from knowledge graph
contextbridge skill list    List installed skills
contextbridge skill install Install a skill from .cbridge package
contextbridge gate <file>   Run quality gate on a file or code snippet
contextbridge watch         Auto-sync knowledge graph on file changes
contextbridge stats         Display knowledge graph statistics
```

---

## MCP Integration

ContextBridge exposes 8 MCP tools that AI agents discover and call:

| Tool | Description |
|------|-------------|
| `contextbridge.search_symbols` | Full-text search across functions, classes, methods |
| `contextbridge.get_call_graph` | Trace call relationships (callers/callees, configurable depth) |
| `contextbridge.get_business_rules` | Retrieve rules filtered by severity |
| `contextbridge.analyze_context` | Run comprehensive context debt analysis |
| `contextbridge.list_skills` | List all installed Agent Skills |
| `contextbridge.execute_skill` | Execute a skill with input data |
| `contextbridge.quality_gate` | Check code against business rules and architecture |
| `contextbridge.stats` | Knowledge graph statistics |

---

## Context Debt Scoring

`contextbridge analyze` produces a 0–100 ContextScore with letter grades:

| Score | Grade | Meaning |
|-------|-------|---------|
| 95+ | A+ | Excellent — AI agents have full context |
| 85–94 | A/B+ | Good — minor documentation gaps |
| 70–84 | B/B-/C+ | Moderate — missing rules and conventions |
| 50–69 | C/D | Poor — significant context debt |
| <50 | F | Critical — AI agents are flying blind |

The analyzer evaluates: documentation coverage, business rule extraction, architecture clarity, test coverage, and freshness.

---

## Project Structure

```
contextbridge/
├── src/contextbridge/          # Main package
│   ├── core/                   # Core engine
│   │   ├── graph.py            # Knowledge graph with SQLite FTS5
│   │   ├── parser.py           # Multi-language code parser (tree-sitter)
│   │   ├── extractor.py        # Business rule & constraint extractor
│   │   └── analyzer.py         # Context debt analyzer
│   ├── agents/                 # Agent integrations
│   │   ├── mcp_server.py       # MCP protocol server (8 tools)
│   │   ├── gate.py             # AI code quality gate
│   │   └── planner.py          # Context-aware task planner
│   ├── skills/                 # Skill system
│   │   ├── compiler.py         # Knowledge graph → Agent Skills
│   │   ├── registry.py         # Skill discovery & versioning
│   │   └── runtime.py          # Sandboxed skill execution
│   ├── storage/                # File system integration
│   │   └── watcher.py          # Auto-sync on file changes
│   └── cli/                    # Command-line interface
│       └── cli.py              # 9 commands
├── skills/                     # Built-in Agent Skills
│   ├── business-rule-check/    # skill.yaml + prompt.md
│   ├── architecture-consistency/
│   ├── code-review/
│   └── knowledge-freshness/
├── tests/                      # Test suite
├── pyproject.toml
└── LICENSE
```

---

## Supported Languages (Tree-Sitter Parsing)

Python, JavaScript, TypeScript, Go, Rust, Java, C, C++, C#, PHP, Ruby, Swift, Kotlin, Scala, Lua, SQL, Bash, YAML, JSON, TOML, Markdown, CSS, SCSS, HTML, Vue, Svelte — with regex fallback for all others.

---

## Dependencies

- **Python** >= 3.11
- **tree-sitter** — Multi-language AST parsing (20+ grammars lazy-loaded)
- **YAML** / **JSON** — Config and manifest parsing
- **SQLite** (stdlib) — Knowledge graph storage with FTS5
- **Typer** — CLI framework
- **Rich** — Terminal output formatting

---

## FAQ

<details>
<summary><strong>Does ContextBridge modify my code?</strong></summary>

No. ContextBridge is **read-only** by default. It parses, indexes, and analyzes your code — it never modifies source files. The quality gate (`gate` command) reports issues but doesn't auto-fix them.
</details>

<details>
<summary><strong>How is this different from GitHub Copilot's workspace indexing?</strong></summary>

Copilot indexes for code completion — what functions exist and their signatures. ContextBridge indexes for **understanding** — why functions exist, what business rules they encode, how they relate. It extracts the implicit knowledge that determines *correctness*, not just *completion*.
</details>

<details>
<summary><strong>What's a "context debt score"?</strong></summary>

It's a quantitative measure of how well your codebase can be understood by AI agents. Low scores mean the AI is missing critical context and likely to make mistakes. Each point in the score comes with specific, actionable recommendations.
</details>

<details>
<summary><strong>Can I use ContextBridge without MCP?</strong></summary>

Yes. The CLI (`contextbridge extract`, `contextbridge analyze`, etc.) works standalone. MCP integration is optional — it's how you feed the extracted context to AI coding agents.
</details>

---

## License

MIT — see [LICENSE](LICENSE) for details.

---

<p align="center">
  <sub>Making AI agents understand your code, not just complete it</sub>
</p>
