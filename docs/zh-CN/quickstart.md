# 快速开始

本指南带你完成环境准备、第一次 dry-run、第一次真实运行和报告查看。

## 1. 环境要求

- Python **3.10+**（推荐 3.11 / 3.12）
- 一个 OpenAI 兼容的 LLM 接口与 API Key（OpenAI、DeepSeek、网关，或本地 Ollama / vLLM）
- 真实执行（非 dry-run）时：已启用的安全工具二进制（`subfinder`、`dnsx`、`httpx`、`nmap`、`nuclei`、`katana`、`ffuf`、`sqlmap`）需在 `PATH` 中

`scopeplane demo` 不需要 API Key 与上述二进制。

## 2. 安装

```bash
git clone https://github.com/liwenjie667-lab/scopeplane.git
cd scopeplane
python -m pip install -e ".[dev]"    # 开发安装
# 或者普通安装：
python -m pip install .
```

验证 CLI：

```bash
scopeplane version
scopeplane --help
scopeplane tools list
```

## 3. 初始化配置

```bash
scopeplane init
```

会在当前目录生成：

- `scopeplane.yaml`：任务、供应商、Agent、审批、工具、存储与报告配置
- `scope.yaml`：授权范围（`allow` 与 `deny` 列表）

已存在的文件会被跳过；使用 `--force` 可覆盖。

## 4. 填写范围

编辑 `scope.yaml`，只写入你已获授权的资产：

```yaml
allow:
  - "example.com"
  - "*.example.com"
  - "192.0.2.10"
  - "192.0.2.0/24"
deny:
  - "admin.example.com"
```

规则说明：

- `example.com` 只匹配根域本身。
- `*.example.com` 匹配子域，不包含根域。
- `192.0.2.10` 匹配单个 IP；`192.0.2.0/24` 匹配 CIDR 网段。
- deny 规则始终优先。
- allow 为空时全部拒绝。

运行前可单独校验目标：

```bash
scopeplane validate-scope https://app.example.com --scope scope.yaml
scopeplane validate-scope https://admin.example.com --scope scope.yaml   # 退出码 1
```

## 5. 配置供应商

编辑 `scopeplane.yaml`：

```yaml
engagement:
  name: "my-engagement"
  goal: "Map the external attack surface and identify low-risk issues for manual verification."
  scope_file: "scope.yaml"

provider:
  type: "openai"
  model: "gpt-4o-mini"
  base_url: "https://api.openai.com/v1"
  api_key_env: "OPENAI_API_KEY"
  json_mode: true

agent:
  dry_run: true
  max_steps: 24

approvals:
  required_for: ["intrusive", "exploit"]
  auto_approve: false
```

在环境变量中设置 API Key（不要把 Key 写进 YAML）：

```bash
export OPENAI_API_KEY="sk-..."
```

PowerShell：

```powershell
$env:OPENAI_API_KEY = "sk-..."
```

常用供应商配置：

| 供应商 | `type` | `base_url` | `model` | `api_key_env` | `json_mode` |
| --- | --- | --- | --- | --- | --- |
| OpenAI | `openai` | `https://api.openai.com/v1` | `gpt-4o-mini` | `OPENAI_API_KEY` | `true` |
| DeepSeek | `openai` | `https://api.deepseek.com/v1` | `deepseek-chat` | `DEEPSEEK_API_KEY` | `true` |
| Ollama | `openai` | `http://127.0.0.1:11434/v1` | 如 `qwen2.5:14b-instruct` | `""` | `false` |
| vLLM / 本地 | `openai` | `http://127.0.0.1:8000/v1` | 部署的模型名 | `""` 或对应变量 | 视服务而定 |
| 离线测试 | `mock` | — | `mock-planner` | — | — |

可直接改用的示例在 `examples/` 目录：`scopeplane.openai.yaml`、`scopeplane.deepseek.yaml`、`scopeplane.ollama.yaml`、`scopeplane.mock.yaml`。

## 6. 环境诊断

```bash
scopeplane doctor --config scopeplane.yaml
```

`doctor` 会校验配置与范围，检查 API Key 环境变量是否设置，并列出每个内置工具的名称、类别、二进制、是否安装与是否启用。

## 7. 第一次 dry-run

```bash
scopeplane run --config scopeplane.yaml --dry-run --session-name first-look
```

dry-run 模式下 ScopePlane 会：

- 请求规划器给出动作，
- 校验工具参数与范围，
- 构造完整的命令行，
- 写入占位证据文件 `evidence/ev-XXXX.json`（包含命令），
- 不执行命令、不要求工具二进制，并跳过审批提示。

查看生成的报告：

```bash
scopeplane report <session-id> --runs-dir runs
```

## 8. 第一次真实运行

将 `scopeplane.yaml` 中的 `agent.dry_run` 设为 `false`（或运行时不加 `--dry-run`）：

```bash
scopeplane run --config scopeplane.yaml --session-name first-live
```

当规划器提出 `intrusive` 或 `exploit` 类工具（例如 `sqlmap`）时，ScopePlane 会打印工具、类别与命令，并询问是否批准：

```text
Approval required (category: exploit)
  Tool: sqlmap
  Command: sqlmap -u 'https://app.example.com/item?id=1' --batch --level 1 --risk 1
Execute this action? [y/N]:
```

- 默认答案为否。
- `--yes`（或 `approvals.auto_approve: true`）会在本次运行中自动批准，仅建议在已获预批准的范围中使用。
- 如果工具二进制缺失，该步骤会记录为 `error`，`stderr` 会说明缺少哪个二进制。

## 9. 安装安全工具

ScopePlane 不内置第三方扫描器。请安装需要启用的二进制并确保在 `PATH` 中：

```bash
# Go 工具（subfinder、dnsx、httpx、nuclei、katana、ffuf）
go install github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest
go install github.com/projectdiscovery/dnsx/cmd/dnsx@latest
go install github.com/projectdiscovery/httpx/cmd/httpx@latest
go install github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest
go install github.com/projectdiscovery/katana/cmd/katana@latest
go install github.com/ffuf/ffuf/v2@latest

# 发行版软件包（名称随发行版不同）
sudo apt install nmap sqlmap
```

用 `scopeplane doctor` 或 `scopeplane tools list` 检查是否可用。

## 10. 离线演示

```bash
scopeplane demo --runs-dir runs
```

演示使用脚本化 mock 规划器与 dry-run，规划一个 `subfinder` 步骤和一个 `httpx` 步骤后结束，适合验证安装与查看报告格式。

## 11. 恢复会话

如果因为 `max_steps` 或运行时间预算而停止：

```bash
scopeplane resume <session-id> --runs-dir runs --max-steps 40
```

恢复时会复用会话中保存的配置快照，无需再次传入配置文件。`--yes` 可自动批准需要审批的动作。

## 12. 结果在哪里

```text
runs/<session-id>/
├── state.json          # 状态、步数预算、token 用量、发现列表
├── settings.json       # 配置快照（不含 API Key）
├── transcript.jsonl    # 每个动作一行 JSON
├── findings.jsonl      # 通过校验的发现
├── evidence/           # ev-0001.json ...
├── report.md
└── report.json
```

## 故障排查

| 现象 | 检查项 |
| --- | --- |
| `API key environment variable '...' is not set` | 设置 `provider.api_key_env` 指定的环境变量，或使用本地接口 / `mock` 供应商。 |
| 供应商拒收 `response_format` | 设置 `provider.json_mode: false`（本地服务常见）。 |
| `Tool binary not found: nmap` | 安装该二进制并确保在 `PATH` 中，或使用 `--dry-run`。 |
| 规划器总提出范围外目标 | 检查 `scope.yaml` 与 goal；范围守卫会阻止执行，但应让目标描述更精确。 |
| 发现被 `invalid_finding` 拒绝 | 发现必须引用至少一个已存在的 `evidence_id`；先让规划器成功执行工具步骤。 |
| 步数预算耗尽 | 运行 `scopeplane resume <session-id> --max-steps N`。 |

## 下一步

- 阅读[架构](architecture.md)了解规划循环与存储。
- 阅读[配置](configuration.md)了解所有字段与默认值。
- 阅读[范围与策略](scope-and-policy.md)了解审批与证据规则。
