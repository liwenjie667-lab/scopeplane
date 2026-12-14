# 常见问题（FAQ）

## 基础

### ScopePlane 是全自动漏洞利用工具吗？

不是。ScopePlane 是带确定性护栏的 AI 辅助规划与执行循环。它可以运行侦察与主动扫描工具，`sqlmap` 仅在审批通过（或 `--yes` / `auto_approve`）时运行。模型只提出动作，范围校验、严格参数 schema、审批策略与证据规则决定是否放行；发现需要人工验证。

### 适合谁使用？

安全工程师、SRC / 漏洞赏金研究人员与授权实验室环境。它适合希望保留确定性控制与审计记录的 AI 工作流，不适合对未授权系统进行无人值守测试。

### 没有 API Key 可以用吗？

可以，离线模式：

```bash
scopeplane demo --runs-dir runs
scopeplane run --config examples/scopeplane.mock.yaml
```

`mock` 供应商是脚本化 / 确定性的。真实规划需要 OpenAI 兼容接口。

### 支持哪些模型供应商？

任何提供 OpenAI 兼容 `POST /chat/completions` 接口的服务均可：OpenAI、DeepSeek、兼容 Azure OpenAI 的网关、vLLM、Ollama、LM Studio 等。配置 `provider.base_url`、`model`、`api_key_env`、`json_mode`。本地服务通常设置 `api_key_env: ""` 且 `json_mode: false`。

### 会把范围或工具输出发给模型供应商吗？

会。规划提示包含任务目标、范围列表、工具目录，以及有限长度的转录 / 观测摘要（受 `history_limit`、`observation_limit` 控制）。原始证据文件保存在本地 `runs/`，但摘要会发送到配置的供应商。如果任务数据需要留在本机，请使用本地模型。

## 安装与工具

### 为什么出现 `Tool binary not found: nmap`？

工具已启用但二进制未安装或不在 `PATH` 中。安装该工具，或使用 `--dry-run`（不要求二进制）。`scopeplane doctor` 会显示哪些二进制可用。

### 必须安装全部六个工具吗？

不需要。把 `tools.enabled` 设置为已安装的工具即可。规划器只能看到启用的工具，其他名称会被拒绝。

### `scopeplane doctor` 提示未设置 API Key 是什么原因？

`doctor` 检查 `provider.api_key_env` 指定的环境变量。请在同一个 shell 中设置该变量，或使用 `mock` / 本地接口。普通 dry-run 规划仍需要可用的供应商，只有 `demo` / `mock` 完全离线。

### `ffuf` 如何指定字典？

在动作参数中传入（`"wordlist": "path/to/list.txt"`），或配置 `tools.default_wordlist` 后省略该参数；Agent 会在参数校验前注入默认值。

## 运行会话

### dry-run 与真实运行的区别？

| | Dry-run | 真实运行 |
| --- | --- | --- |
| 校验参数与范围 | 是 | 是 |
| 构造命令 | 是 | 是 |
| 需要工具二进制 | 否 | 是 |
| 执行子进程 | 否 | 是 |
| exploit / intrusive 审批 | 否（仅记录元数据） | 是，除非 `--yes` / `auto_approve` |
| 写入证据 | 含命令的占位证据 | 输出、退出码、解析结果 |

### 如何控制步数与成本？

- `agent.max_steps` / `--max-steps`
- `agent.max_runtime_seconds`
- `agent.history_limit` 与 `agent.observation_limit`
- `provider.max_tokens`

会话会记录 token 用量（`prompt_tokens`、`completion_tokens`）。

### 如何恢复会话？

```bash
scopeplane resume <session-id> --runs-dir runs --max-steps 40
```

CLI 会加载会话保存的配置快照与范围。`--yes` 可自动批准需要审批的步骤。

### 为什么发现被拒绝？

可能的状态：

- `invalid_finding`：缺少证据 ID、证据 ID 不存在，或模型校验失败（缺少 title/target/description，severity/confidence 非法）。
- `scope_denied`：发现目标在 allow 之外或命中 deny 规则。

发现必须引用同一会话中工具步骤产生的已存在证据文件。

## 报告与输出

### 报告写到哪里？

会话结束时写入 `runs/<session-id>/report.md` 与 `runs/<session-id>/report.json`。也可以随时手动渲染：

```bash
scopeplane report <session-id> --format json --output report.json
```

### 为什么 dry-run 报告里没有发现？

dry-run 步骤只生成带命令参数的占位证据，没有实际工具输出。规划器无法合理地引用未观察到的漏洞证据。需要证据驱动发现时，请使用带审批的真实运行。

### 报告包含敏感数据吗？

报告包含范围、命令、目标名称、发现文本与证据 ID；证据文件包含 stdout/stderr 摘要。请将整个 `runs/` 目录视为敏感数据。

## 开发与排障

### 供应商返回 HTTP 400，提示 `response_format` 不支持

该接口可能不支持 JSON mode。设置 `provider.json_mode: false`；ScopePlane 仍会在提示词中要求 JSON，并解析代码围栏中的 JSON。

### 模型总是返回非法动作

ScopePlane 会记录 `invalid_response` 步骤，连续三次失败后以 `failed` 结束会话。检查模型是否遵守 JSON 约定，尝试更强的模型或降低 `temperature`；可查看 `transcript.jsonl` 中的原始响应。

### 如何新增工具或供应商？

见[内置工具](tools.md)与[快速开始](quickstart.md)。

### 为什么没有通用 shell 工具？

范围校验需要明确的目标提取，参数数组执行也能消除 shell 元字符注入。新能力应以类型化适配器的形式添加，实现 `targets()` 与 `build_command()`。

### 支持 Windows 吗？

支持。CLI 与测试是纯 Python，可在 Windows PowerShell、Linux、macOS 上运行。安全工具二进制需单独安装并在 `PATH` 中；YAML 中的路径建议使用正斜杠。
