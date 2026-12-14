<div align="center">

# ScopePlane

**面向授权渗透测试、安全研究与 SRC 场景的 AI 原生、范围感知自主安全测试智能体。**

<sub>LLM 规划 · 确定性护栏 · 证据优先报告</sub>

<br/>

[![CI](https://github.com/liwenjie667-lab/scopeplane/actions/workflows/ci.yml/badge.svg)](https://github.com/liwenjie667-lab/scopeplane/actions/workflows/ci.yml)
[![Docs](https://github.com/liwenjie667-lab/scopeplane/actions/workflows/docs.yml/badge.svg)](https://github.com/liwenjie667-lab/scopeplane/actions/workflows/docs.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Ruff](https://img.shields.io/badge/lint-ruff-46a2f1.svg)](https://github.com/astral-sh/ruff)
[![mypy](https://img.shields.io/badge/type--checked-mypy-blue.svg)](https://mypy-lang.org/)

<br/>

[快速开始](#快速开始) · [特性](#为什么选择-scopeplane) · [工具](#内置工具) · [CLI](#cli-一览) · [文档](#文档) · [路线图](#路线图) · [English](README.md)

</div>

## 联系

- 维护者：liwenjie667-lab
- GitHub Issues：https://github.com/liwenjie667-lab/scopeplane/issues
- 邮箱：liwenjie667@gmail.com
- Telegram：[@liwenjie667](https://t.me/liwenjie667)
- X / Twitter：[@liwenjiem](https://x.com/liwenjiem)
- 抖音：[抖音主页](https://www.douyin.com/user/self?from_tab_name=main&showSubTab=video&showTab=post)
- GitHub 主页：https://github.com/liwenjie667-lab

---

> [!WARNING]
> **仅限授权使用。** 只对你拥有或已获得明确授权的系统使用 ScopePlane。范围守卫是工程护栏，不能替代正式授权协议与人工验证。

ScopePlane 把 LLM 规划器与确定性的工程护栏组合在一起：模型只负责提出动作，ScopePlane 会在**任何命令执行前**用范围与审批策略校验每一个工具参数。工具输出落盘为证据，发现必须引用已存在的证据，每个会话都会生成可复现的 Markdown / JSON 报告。

```text
规划 ─► 范围校验 ─► 审批策略 ─► 无 shell 执行 ─► 证据 ─► 报告
```

## 目录

- [联系](#联系)
- [为什么选择 ScopePlane](#为什么选择-scopeplane)
- [架构](#架构)
- [快速开始](#快速开始)
- [内置工具](#内置工具)
- [配置](#配置)
- [CLI 一览](#cli-一览)
- [范围、审批与证据模型](#范围审批与证据模型)
- [会话产物](#会话产物)
- [项目结构](#项目结构)
- [文档](#文档)
- [路线图](#路线图)
- [贡献](#贡献)
- [安全](#安全)
- [许可证](#许可证)

## 为什么选择 ScopePlane

### 从设计上保证安全

- **默认拒绝的范围守卫**：支持域名、通配子域（`*.example.com`，不含根域）、IP 与 CIDR；deny 规则优先；allow 列表为空时拒绝所有目标；格式错误的规则在加载时即被拒绝。
- **证据优先的发现机制**：记录 finding 时必须引用会话中已存在的 `evidence_ids`，且目标必须在范围内，模型无法凭空写入无证据漏洞。
- **人机协同审批**：按工具类别触发审批（默认 `intrusive`、`exploit`；`--yes` 可在单次运行中自动批准）。
- **无 shell 执行**：每条命令都由严格的 Pydantic 参数模型构造，并以参数数组方式执行（`subprocess.run`，`shell=False`）。

### 工作流

- **全流程 dry-run**：校验参数、范围与审批信息并记录完整命令，不执行任何外部程序，也不依赖工具二进制。
- **模型供应商无关**：兼容任意 OpenAI `/chat/completions` 接口，包括 OpenAI、DeepSeek、vLLM、Ollama 与各类网关；内置 `mock` 供应商用于测试与离线演示。
- **可审计、可恢复的会话**：每个会话在 `runs/<session-id>/` 下保存状态、执行转录、证据文件、发现与报告，支持 `scopeplane resume` 断点续跑。
- **可检查的历史记录**：`scopeplane sessions list` 查看所有已保存会话，`scopeplane report` 可随时重新生成 Markdown 或 JSON 报告。

### 工程化

- 严格类型标注（Pydantic v2）、pytest 测试、ruff、mypy、多版本 CI、CodeQL、Dependabot、MkDocs 文档站与 Docker。
- 双语文档：完整英文指南与简体中文指南（`docs/zh-CN/` 与本文档）。

## 架构

```mermaid
flowchart LR
    CLI[CLI 与配置] --> AG[Agent 编排器]
    AG -->|规划提示词| LLM[LLM 供应商<br/>OpenAI 兼容或 mock]
    LLM -->|JSON 动作| AG
    AG --> SG[范围引擎]
    SG -->|范围内| AP[审批策略]
    AP -->|已批准或 dry-run| TR[工具注册表]
    AP -->|需要审批| HITL[人工审批]
    HITL -->|批准| TR
    TR --> T[subfinder · dnsx · httpx · nmap · nuclei · katana · ffuf · sqlmap]
    T --> EV[证据库与转录]
    EV --> AG
    EV --> RP[Markdown / JSON 报告]
    AG --> SS[会话状态与配置快照]
```

Agent 主循环刻意保持小而可审计：

1. 根据任务目标、范围、工具目录与最近转录构造规划提示词。
2. 要求模型只返回一个 JSON 动作：`run_tool`、`record_finding` 或 `finish`。
3. 用对应工具的 Pydantic 模型校验参数。
4. 对每个目标调用范围引擎（`Scope.validate`）。
5. 根据工具类别应用审批策略。
6. 以参数数组方式执行命令（或在 `dry_run` 下仅记录命令）。
7. 持久化证据、转录与会话状态。
8. 会话结束时生成 `report.md` 与 `report.json`。

## 快速开始

> **环境要求：** Python 3.10+。真实执行（非 dry-run）时需要把 `subfinder`、`dnsx`、`httpx`、`nmap`、`nuclei`、`katana`、`ffuf`、`sqlmap` 安装到 `PATH`；`scopeplane demo` 不需要 API Key 或这些工具。

### 安装

```bash
git clone https://github.com/liwenjie667-lab/scopeplane.git
cd scopeplane
python -m pip install -e ".[dev]"    # 或者：python -m pip install .
```

### 配置并运行

```bash
scopeplane init                       # 生成 scopeplane.yaml 与 scope.yaml
# 1. 编辑 scope.yaml，填写已获授权的测试范围。
# 2. 编辑 scopeplane.yaml，配置供应商、模型、审批与 runs_dir。

export OPENAI_API_KEY="sk-..."        # PowerShell：$env:OPENAI_API_KEY = "sk-..."

scopeplane doctor
scopeplane validate-scope https://app.example.com --scope scope.yaml
scopeplane run --config scopeplane.yaml --dry-run --session-name first-look
scopeplane run --config scopeplane.yaml --session-name first-look
```

`scopeplane run` 会在会话结束时写入 `runs/<session-id>/report.md` 与 `report.json`。建议先用 `--dry-run` 审查计划、范围判定与生成命令。

### 离线演示

无需 API Key 与外部二进制——脚本化 mock 规划器同样会完整走通范围校验、证据占位落盘与报告生成。

```bash
scopeplane demo --runs-dir runs
scopeplane sessions list --runs-dir runs
```

### 示例配置

`examples/` 下提供了配合 `examples/scope.yaml` 使用的配置：

```bash
scopeplane doctor --config examples/scopeplane.openai.yaml
scopeplane run --config examples/scopeplane.deepseek.yaml --dry-run
scopeplane run --config examples/scopeplane.ollama.yaml --dry-run
scopeplane run --config examples/scopeplane.mock.yaml
```

使用真实配置前请先替换示例中的占位范围。

## 内置工具

| 工具 | 类别 | 二进制 | 参数（严格 schema） | 说明 |
| --- | --- | --- | --- | --- |
| `subfinder` | passive | `subfinder` | `domain` | 被动子域枚举（`-silent`）。 |
| `dnsx` | passive | `dnsx` | `domain`、`record_types` | DNS 记录解析，JSONL 输出。 |
| `httpx` | active | `httpx` | `url`、`tech_detect`、`status_code`、`title` | JSONL 输出解析为结构化观测。 |
| `nmap` | active | `nmap` | `target`、`ports` 或 `top_ports`、`service_detection` | `-Pn -sV -oX -`，解析为端口/服务记录。 |
| `nuclei` | active | `nuclei` | `target`、`severity`、`tags` | JSONL 输出；severity 列表会被校验。 |
| `katana` | active | `katana` | `url`、`depth`、`js_crawl` | 网页抓取与端点发现，JSONL 输出。 |
| `ffuf` | active | `ffuf` | `url`（必须包含 `FUZZ`）、`wordlist`、`match_codes` | 可用 `tools.default_wordlist` 补齐字典。 |
| `sqlmap` | exploit | `sqlmap` | `url`（必须包含 `?`）、`batch`、`level`、`risk`、`technique` | 默认策略下需要人工审批。 |

命令以参数数组方式执行（`subprocess.run`，`shell=False`）。JSON / XML 解析器将输出归一化；原始输出按 `tools.max_output_chars` 截断后保存到 `evidence/ev-XXXX.json`。每个参数与生成命令详见[工具文档](docs/zh-CN/tools.md)。

## 配置

`scopeplane.yaml` 示例：

```yaml
engagement:
  name: "example-engagement"
  goal: "Map the external attack surface and identify low-risk issues for manual verification."
  scope_file: "scope.yaml"

provider:
  type: "openai"                 # openai | mock（别名：openai-compatible、deepseek、ollama、local）
  model: "gpt-4o-mini"
  base_url: "https://api.openai.com/v1"
  api_key_env: "OPENAI_API_KEY"
  temperature: 0.1
  max_tokens: 1600
  timeout_seconds: 60
  json_mode: true
  max_retries: 2

agent:
  max_steps: 24
  max_runtime_seconds: 3600
  dry_run: true
  history_limit: 16
  observation_limit: 6000

approvals:
  required_for: ["intrusive", "exploit"]
  auto_approve: false

tools:
  enabled: ["subfinder", "dnsx", "httpx", "nmap", "nuclei", "katana", "ffuf", "sqlmap"]
  command_timeout_seconds: 300
  max_output_chars: 20000
  default_wordlist: null

storage:
  runs_dir: "runs"

report:
  title: "ScopePlane Security Assessment Report"
  include_scope_table: true
```

`scope.yaml` 示例：

```yaml
allow:
  - "example.com"
  - "*.example.com"
  - "192.0.2.10"
  - "192.0.2.0/24"
deny:
  - "admin.example.com"
```

API Key 从 `provider.api_key_env` 指定的环境变量读取。DeepSeek 使用 `base_url: https://api.deepseek.com/v1` 与 `model: deepseek-chat`；Ollama 使用 `base_url: http://127.0.0.1:11434/v1`、空的 `api_key_env` 与 `json_mode: false`。完整字段说明见[配置文档](docs/zh-CN/configuration.md)。

## CLI 一览

| 命令 | 用途 |
| --- | --- |
| `scopeplane init` | 生成初始 `scopeplane.yaml` 与 `scope.yaml`。 |
| `scopeplane doctor` | 校验配置/范围，检查 API Key 环境变量与工具可用性。 |
| `scopeplane tools list` | 查看内置工具、类别、二进制与启用状态。 |
| `scopeplane sessions list` | 按更新时间倒序列出已保存会话（支持 `--json`）。 |
| `scopeplane validate-scope TARGET --scope scope.yaml` | 校验单个目标，拒绝时退出码为 `1`。 |
| `scopeplane run --config scopeplane.yaml` | 启动新会话（`--dry-run`、`--yes`、`--max-steps`、`--goal`、`--session-name`）。 |
| `scopeplane resume SESSION_ID --runs-dir runs` | 恢复历史会话（`--max-steps`、`--yes`）。 |
| `scopeplane report SESSION_ID --format markdown\|json` | 从会话生成报告（支持 `--output PATH`）。 |
| `scopeplane demo --runs-dir runs` | 使用 mock 规划器的离线 dry-run 演示。 |
| `scopeplane version` | 输出版本号。 |

## 范围、审批与证据模型

| 方面 | 行为 |
| --- | --- |
| **范围规则** | 域名（`example.com`）、通配子域（`*.example.com`，不含根域）、IP、CIDR。deny 规则优先；allow 为空时全部拒绝；格式错误的规则（如 `*.`、无效 CIDR）会在加载时被拒绝。 |
| **工具类别** | `passive`、`active`、`intrusive`、`exploit`。`approvals.required_for` 指定需要人工审批的类别（默认 `intrusive`、`exploit`）；`sqlmap` 属于 `exploit`。 |
| **Dry-run** | 校验参数、范围与审批标记，将完整命令记录为证据，跳过执行与审批提示，不要求本机安装工具。 |
| **自动批准** | `--yes`（或 `approvals.auto_approve: true`）会在本次运行中跳过审批提示，仅建议在已获授权的预批准范围内使用。 |
| **证据优先** | `record_finding` 要求目标在范围内，且所有 `evidence_ids` 均存在于 `runs/<session-id>/evidence/`，否则会被拒绝，无法写入无证据发现。 |
| **会话记录** | 步骤追加到 `transcript.jsonl`，发现写入 `findings.jsonl`，证据保存于 `evidence/`；报告由这些记录生成。 |

## 会话产物

```text
runs/
└── 20261215-001500-first-look/
    ├── state.json          # 状态、步数预算、token 用量、发现列表
    ├── settings.json       # 配置快照（不含 API Key）
    ├── transcript.jsonl    # 每个规划动作一行 JSON
    ├── findings.jsonl      # 通过校验的发现
    ├── evidence/
    │   ├── ev-0001.json    # 命令、stdout/stderr 摘要、解析结果
    │   └── ev-0002.json
    ├── report.md
    └── report.json
```

## 项目结构

```text
scopeplane/
├── src/scopeplane/
│   ├── agent.py            # 规划循环、审批、证据与发现
│   ├── cli.py              # Typer CLI
│   ├── config.py           # Pydantic 配置与范围解析
│   ├── models.py           # Action、Finding、Observation、SessionState
│   ├── policy.py           # 审批策略
│   ├── prompts.py          # 系统提示词与规划提示词
│   ├── providers.py        # OpenAI 兼容与 mock 供应商
│   ├── report.py           # Markdown / JSON 报告生成
│   ├── scope.py            # 默认拒绝的范围引擎
│   ├── storage.py          # 会话存储与证据持久化
│   └── tools.py            # 参数模型、命令构造、解析器、注册表
├── tests/                  # 单元与 CLI 测试（不依赖网络或外部二进制）
├── docs/                   # 英文与中文 MkDocs 文档
├── examples/               # 供应商与范围示例
├── .github/                # CI、文档部署、CodeQL、Release、Dependabot、模板
└── pyproject.toml
```

## 文档

| 从这里开始 | 深入阅读 |
| --- | --- |
| [快速开始](docs/zh-CN/quickstart.md) | [架构](docs/zh-CN/architecture.md) |
| [配置](docs/zh-CN/configuration.md) | [内置工具](docs/zh-CN/tools.md) |
| [范围与策略](docs/zh-CN/scope-and-policy.md) | [CLI 参考](docs/zh-CN/cli-reference.md) |
| [FAQ](docs/zh-CN/faq.md) | [English docs](docs/index.md) |

- 在线文档：**https://liwenjie667-lab.github.io/scopeplane/**
- 英文文档：[`docs/`](docs/index.md)
- 中文文档：[`docs/zh-CN/`](docs/zh-CN/index.md)
- 英文 README：[README.md](README.md)

## 路线图

- **v0.1.0**：基础能力——范围引擎、审批、六个内置工具适配器、OpenAI 兼容与 mock 供应商、会话、证据库、Markdown / JSON 报告、CLI、测试、CI、文档。
- **v0.2.0** *（进行中）*：已交付 `dnsx`、`katana` 适配器与 `scopeplane sessions list`；后续为更多适配器（`whatweb`、`naabu`、`testssl`）、HTML / SARIF 报告、供应商配置与会话对比。
- **v0.3.0**：插件 API、MCP 集成、多智能体角色工作流、可选 TUI。
- **v0.4.0**：签名证据包、团队工作区、策略即代码包。

详见 [ROADMAP.md](ROADMAP.md)。

## 贡献

欢迎贡献，请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。

```bash
python -m pip install -e ".[dev]"
ruff check . && ruff format --check .
mypy src
pytest -q
mkdocs build --strict
```

适合作为首个贡献的方向：新增工具适配器（包含严格参数模型与解析器）、供应商兼容修复、文档翻译、测试覆盖。

## 安全

ScopePlane 自身的漏洞请通过 GitHub Security Advisories 或邮箱 `liwenjie667@gmail.com` 私下报告，详见 [SECURITY.md](SECURITY.md)。

ScopePlane 仅用于授权安全测试。AI 生成的计划与发现可能存在错误，请在对外报告前人工复核。

## 许可证

[MIT](LICENSE) © 2026 liwenjie667-lab
