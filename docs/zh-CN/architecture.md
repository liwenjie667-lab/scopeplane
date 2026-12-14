# 架构

本文说明 ScopePlane 的组件划分、规划循环与存储设计，以及扩展点。

## 设计目标

1. **模型提案，确定性代码决策**：LLM 输出视为不可信输入。范围校验、参数 schema、审批策略与证据校验都在 Python 中完成，而不是依赖提示词。
2. **默认拒绝**：allow 为空时全部拒绝；deny 规则优先；缺少证据的发现直接拒绝。
3. **默认可审计**：每个规划动作、命令、输出摘要、解析结果与发现都保存在可预测的会话目录中。
4. **工程可用**：依赖少、代码有类型、配置严格校验、默认先 dry-run、会话可恢复、报告可复现。
5. **供应商无关**：兼容任意 OpenAI `/chat/completions` 接口；mock 供应商保证测试离线且确定。

## 组件总览

```mermaid
flowchart LR
    CLI[cli.py<br/>Typer 命令] --> CFG[config.py<br/>配置与范围解析]
    CLI --> AG[agent.py<br/>编排器]
    AG --> PR[prompts.py<br/>系统与规划提示词]
    AG --> PV[providers.py<br/>OpenAI 兼容 / mock]
    AG --> SG[scope.py<br/>范围引擎]
    AG --> PO[policy.py<br/>审批策略]
    AG --> TR[tools.py<br/>注册表与适配器]
    AG --> ST[storage.py<br/>会话存储]
    AG --> RP[report.py<br/>Markdown / JSON 报告]
    TR --> RUN[subprocess.run<br/>参数数组，无 shell]
    ST --> FS[(runs/session-id)]
    RP --> FS
```

| 模块 | 职责 |
| --- | --- |
| `cli.py` | 解析 Typer 命令与参数，加载配置，构造 provider / registry / store，处理人工审批提示与输出。 |
| `config.py` | Pydantic `Settings` 模型（`extra="forbid"`）、YAML 加载、范围解析顺序。 |
| `models.py` | 共享模型：`Action`、`Finding`、`Observation`、`ScopeDecision`、`SessionState`。 |
| `scope.py` | 从 URL / 主机中提取 host，并按域名、通配子域、IP、CIDR 的 allow / deny 规则匹配。 |
| `policy.py` | 将工具类别映射到审批要求，生成命令预览。 |
| `tools.py` | 六个内置工具的严格 Pydantic 参数模型、命令构造器、输出解析器与 `ToolRegistry`。 |
| `providers.py` | `Provider` 协议、`OpenAICompatibleProvider`（httpx + 重试）、`MockProvider`（脚本化 JSON 动作）。 |
| `prompts.py` | 系统指令与由状态、范围、工具目录、转录拼装的规划提示词。 |
| `agent.py` | 规划 → 校验 → 执行 → 观察 → 报告的循环，预算控制、证据落盘、发现校验与恢复。 |
| `storage.py` | 安全的会话目录处理、状态/配置快照、JSONL 转录/发现、证据文件与报告写入。 |
| `report.py` | 生成 JSON 报告结构与 Markdown 报告（摘要、范围、发现、时间线、局限说明）。 |

## 单步数据流

```mermaid
sequenceDiagram
    participant CLI
    participant Agent
    participant Provider as LLM 供应商
    participant Scope as 范围引擎
    participant Policy as 审批策略
    participant Tool as 工具适配器
    participant Store as 会话存储
    participant Report as 报告生成器

    CLI->>Agent: run(name, goal)
    Agent->>Store: 创建会话（state、配置快照）
    loop 直到 finish 或预算耗尽
        Agent->>Store: 读取转录
        Agent->>Provider: complete(系统提示 + 规划提示)
        Provider-->>Agent: JSON 动作（不可信文本）
        Agent->>Agent: parse_action() 与 Pydantic 校验
        alt run_tool
            Agent->>Tool: validate_args(args)
            Agent->>Scope: validate(targets)
            Scope-->>Agent: allow / deny + 原因
            Agent->>Policy: requires_approval(tool)
            opt intrusive / exploit 且非 dry-run
                Agent->>CLI: approval_callback(tool, args, command)
                CLI-->>Agent: 批准 / 拒绝
            end
            alt dry-run
                Agent->>Store: 保存占位证据（仅命令）
            else 已批准且非 dry-run
                Agent->>Tool: build_command(args)
                Agent->>Tool: subprocess.run(command)
                Tool-->>Agent: stdout / stderr / exit code
                Agent->>Tool: parse(stdout)
                Agent->>Store: 保存证据
            end
        else record_finding
            Agent->>Store: evidence_exists(evidence_ids)
            Agent->>Scope: validate(finding.target)
            Agent->>Store: 追加 finding
        else finish
            Agent->>Agent: status = completed
        end
        Agent->>Store: 追加转录，保存状态
    end
    Agent->>Report: render_report(state, transcript, settings)
    Report-->>Agent: markdown + json
    Agent->>Store: 写 report.md、report.json
```

## 动作协议

每一步模型必须只返回一个 JSON 对象，包含 `action` 字段：

=== "调用工具"

    ```json
    {
      "thought": "先做被动子域枚举。",
      "action": "run_tool",
      "tool": "subfinder",
      "args": {"domain": "example.com"}
    }
    ```

=== "记录发现"

    ```json
    {
      "thought": "HTTP 探测发现公开的管理入口。",
      "action": "record_finding",
      "finding": {
        "title": "管理入口对外暴露",
        "severity": "low",
        "confidence": 0.6,
        "target": "https://app.example.com",
        "category": "exposure",
        "description": "观察到可公开访问的登录页，需要人工确认。",
        "evidence_ids": ["ev-0002"],
        "remediation": "限制访问或增加认证控制。"
      }
    }
    ```

=== "结束"

    ```json
    {
      "thought": "当前范围内目标已覆盖。",
      "action": "finish",
      "summary": "已枚举 example.com 并探测主应用，未确认高置信度问题。"
    }
    ```

`parse_action()` 容忍 markdown 代码围栏，并会尝试从文本中提取第一个 JSON 对象。非法 JSON 或 schema 校验失败会记录为 `invalid_response`；连续 3 次失败会以状态 `failed` 结束会话。

## 确定性护栏

### 1. 工具参数 schema

每个工具都有 Pydantic 参数模型（`extra="forbid"`）和校验器：

- 主机必须是合法 hostname / IP，且不能以 `-` 开头（防止选项注入）；
- URL 必须以 `http://` 或 `https://` 开头，不含空白或控制字符，host 必须合法；
- `ffuf` URL 必须包含 `FUZZ`；`sqlmap` URL 必须包含查询串；
- `severity`、`tags`、`match_codes`、`ports`、`level`、`risk`、`technique` 受模式或范围限制。

### 2. 范围校验

参数校验之后、审批与执行之前，`tool.targets(args)` 提取目标并逐个调用 `Scope.validate()`。校验使用解析后的 host；deny 规则优先；allow 为空则拒绝。范围外目标不会构造执行命令。

### 3. 审批策略

每个工具声明类别：`passive`、`active`、`intrusive`、`exploit`。`approvals.required_for` 指定需要人工审批的类别（默认 `intrusive`、`exploit`；内置工具中只有 `sqlmap` 属于 `exploit`）。非 dry-run 且未使用 `--yes` / `auto_approve` 时，通过 CLI 回调请求审批；没有回调视为拒绝。

### 4. 证据优先的发现

只有满足以下条件，`record_finding` 才会被接受：

- `evidence_ids` 非空，且每个 ID 都对应 `runs/<session-id>/evidence/` 下已存在的文件；
- finding 的 target 解析出的 host 在范围内；
- finding 通过 Pydantic 校验（title、severity、confidence 范围、target、description 必需）。

发现的 ID 由服务端生成（`F-001`、`F-002`……）；证据 ID 由步骤号生成（`ev-0001`……），dry-run 步骤也会生成占位证据。

## 会话生命周期与存储

```text
runs/<session-id>/
├── state.json          # SessionState：状态、步数、预算、token、发现
├── settings.json       # 完整 Settings 快照，用于恢复与重新生成报告
├── transcript.jsonl    # 每个规划步骤一行 JSON
├── findings.jsonl      # 被接受的发现
├── evidence/ev-XXXX.json
├── report.md
└── report.json
```

会话 ID 为时间戳 + slug（`YYYYMMDD-HHMMSS-name`），冲突时追加数字后缀。`SessionStore._safe_id()` 在访问文件系统前拒绝路径穿越与不安全字符。

会话状态：

| 状态 | 含义 |
| --- | --- |
| `running` | 循环进行中（步骤之间持久化）。 |
| `completed` | 规划器返回了 `finish`。 |
| `max_steps_reached` | 步数预算耗尽；可用更大的 `--max-steps` 恢复。 |
| `budget_exhausted` | 运行时间预算（`max_runtime_seconds`）耗尽。 |
| `failed` | 供应商错误，或连续 3 次非法响应。 |

`scopeplane resume` 会读取 `state.json` 与 `settings.json`，沿用会话状态中保存的范围，重置状态为 `running` 后继续。已完成的会话不会被修改。

## 失败处理

| 失败场景 | 行为 |
| --- | --- |
| 供应商 HTTP / 网络错误 | 对可重试状态/错误按 `provider.max_retries` 重试；仍失败则记录 `provider_error`，会话状态 `failed`，仍生成报告。 |
| 模型响应非法 | 记录为 `invalid_response`；连续 3 次失败结束会话。 |
| 未知 / 未启用工具 | 记录为 `denied`，规划器可在下一步调整。 |
| 参数非法 | 记录为 `invalid_args` 并附校验信息；不执行命令。 |
| 范围外目标 | 记录为 `scope_denied` 与原因；不生成证据、不构造命令。 |
| 审批被拒绝 | 记录为 `approval_denied`；不执行命令。 |
| 二进制缺失 | 步骤状态 `error`，stderr 说明缺失的二进制。 |
| 命令超时 | 步骤状态 `timeout`，保留部分输出。 |
| 解析失败 | `parsed` 为 `null`，原始 stdout 摘要仍保存在证据文件。 |

## 设计决策

- **不提供通用 shell 工具**：Agent 只能调用已注册的适配器与类型化参数，范围校验需要明确的目标提取，也消除了 shell 元字符注入路径。
- **证据 ID 按步骤编号**：简单、确定，且在转录中可见，方便规划器引用。
- **提示词只包含转录摘要**：`history_limit` 与 `observation_limit` 控制上下文长度与 token 消耗。
- **每个会话保存配置快照**：恢复与报告生成无需原始配置文件，报告反映运行时的实际配置。
- **Provider 协议很小**：`complete(messages) -> LLMResponse`，测试与新供应商都无需改动主循环。
- **dry-run 不弹审批**：既然不执行命令，就跳过审批提示，但在转录中保留 `approval_required` 元数据。

## 扩展点

1. **新增工具适配器**：添加 Pydantic 参数模型、`BaseTool` 子类、注册、文档与测试。
2. **新增供应商**：实现 `Provider` 协议，或复用 `OpenAICompatibleProvider` 并配置不同的 `base_url`。
3. **报告格式**：`build_json_report()` 生成结构化数据，可在此基础上增加 HTML、SARIF 等渲染器。
4. **CLI 命令**：在 `cli.py` 中组合 `Settings`、`Scope`、`SessionStore` 与 `Agent` 添加新命令。

## 已知局限

- AI 生成的计划与发现可能存在遗漏或错误，必须人工验证。
- 内置工具作为外部二进制执行，ScopePlane 不负责安装与沙箱隔离。
- 解析器覆盖常见输出格式，但不保证兼容所有工具版本。
- 范围引擎基于 host / IP 匹配；网络层强制（防火墙、代理 allow list）仍由操作者负责。
- Agent 主循环为单线程顺序执行。
