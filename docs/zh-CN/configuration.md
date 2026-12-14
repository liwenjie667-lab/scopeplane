# 配置

ScopePlane 使用 YAML 配置文件（默认 `scopeplane.yaml`）与范围文件（默认 `scope.yaml`）。可用 `scopeplane init` 生成模板。

## 加载与校验

- `load_settings(path)` 解析 YAML，并用 `extra="forbid"` 的 Pydantic 模型校验；未知字段会抛出 `ConfigError`。
- `provider.api_key_env` 是**环境变量名**，不是 API Key 本身；Key 在请求时读取。
- 范围解析顺序（`resolve_scope`）：
  1. `--scope PATH` 命令行参数；
  2. 配置中的内联 `scope.allow` / `scope.deny`（任一非空即生效）；
  3. `engagement.scope_file`（相对配置文件所在目录解析）；
  4. 以上都没有时抛出 `ConfigError`（"No scope configured"）。
- 不会自动加载 `.env` 文件；请在 shell 或进程管理器中导出环境变量。

## 顶层结构

```yaml
engagement: {}
provider: {}
agent: {}
approvals: {}
tools: {}
storage: {}
report: {}
scope: {}
```

## `engagement`

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `name` | string | `"default"` | 任务名称，写入会话状态与报告。 |
| `goal` | string | `"Perform a scoped, evidence-driven security assessment."` | 传给规划器的任务目标，可用 `--goal` 临时覆盖。 |
| `scope_file` | string 或 null | `null` | 范围 YAML 文件路径（相对配置文件）。 |

## `provider`

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `type` | string | `"openai"` | `openai`（别名：`openai-compatible`、`deepseek`、`ollama`、`local`）或 `mock`。 |
| `model` | string | `"gpt-4o-mini"` | 传给接口的模型名。 |
| `base_url` | string | `"https://api.openai.com/v1"` | OpenAI 兼容基础地址；若以 `/chat/completions` 结尾则原样使用，否则追加 `/chat/completions`。 |
| `api_key_env` | string | `"OPENAI_API_KEY"` | 保存 API Key 的环境变量名；空字符串表示不发送 Key（本地接口）。 |
| `temperature` | float（0–2） | `0.1` | 采样温度。 |
| `max_tokens` | int（≥64） | `1600` | 最大补全 token 数。 |
| `timeout_seconds` | float（>0） | `60.0` | 单次 HTTP 请求超时。 |
| `json_mode` | bool | `true` | 发送 `response_format: {"type": "json_object"}`；本地服务不支持时设为 `false`。 |
| `max_retries` | int（0–10） | `2` | 对网络错误及 HTTP 408/409/425/429/500/502/503/504 的重试次数。 |

### 供应商配置示例

=== "OpenAI"

    ```yaml
    provider:
      type: "openai"
      model: "gpt-4o-mini"
      base_url: "https://api.openai.com/v1"
      api_key_env: "OPENAI_API_KEY"
      json_mode: true
    ```

=== "DeepSeek"

    ```yaml
    provider:
      type: "openai"
      model: "deepseek-chat"
      base_url: "https://api.deepseek.com/v1"
      api_key_env: "DEEPSEEK_API_KEY"
      json_mode: true
    ```

=== "Ollama（本地）"

    ```yaml
    provider:
      type: "openai"
      model: "qwen2.5:14b-instruct"
      base_url: "http://127.0.0.1:11434/v1"
      api_key_env: ""
      timeout_seconds: 120
      json_mode: false
      max_retries: 1
    ```

=== "OpenAI 兼容网关"

    ```yaml
    provider:
      type: "openai"
      model: "your-model-name"
      base_url: "https://gateway.internal/v1"
      api_key_env: "GATEWAY_API_KEY"
      json_mode: true
    ```

=== "Mock（离线测试 / 演示）"

    ```yaml
    provider:
      type: "mock"
      model: "mock-planner"
    ```

    普通 `run` 使用无脚本的 mock（直接 finish）；`scopeplane demo` 使用内置脚本化计划。

### 请求格式

ScopePlane 发送标准 chat completion 请求：

```json
{
  "model": "gpt-4o-mini",
  "messages": [
    {"role": "system", "content": "..."},
    {"role": "user", "content": "..."}
  ],
  "temperature": 0.1,
  "max_tokens": 1600,
  "response_format": {"type": "json_object"}
}
```

要求 `choices[0].message.content` 包含 JSON 动作（字符串或文本片段列表）。若响应含 `usage.prompt_tokens` / `usage.completion_tokens`，会记入会话的 token 统计。

## `agent`

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `max_steps` | int（1–500） | `24` | 规划动作步数预算，可用 `--max-steps` 覆盖。 |
| `max_runtime_seconds` | int（≥1） | `3600` | 单次 `run` / `resume` 的实际耗时预算。 |
| `dry_run` | bool | `false` | 为 true 时只校验并记录命令，不执行；`--dry-run` 强制开启。 |
| `history_limit` | int（1–200） | `16` | 每次规划提示包含的最近转录条数。 |
| `observation_limit` | int（200–100000） | `6000` | 嵌入提示词的单条观测截断长度。 |

`scopeplane init` 生成的模板默认 `dry_run: true`，方便先审查计划。

## `approvals`

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `required_for` | string 列表 | `["intrusive", "exploit"]` | 非 dry-run 时需要人工审批的工具类别，可选 `passive`、`active`、`intrusive`、`exploit`。 |
| `auto_approve` | bool | `false` | 所有运行自动批准；`--yes` 只对当次运行生效。 |

dry-run 模式下不执行命令，因此跳过审批提示，但转录中仍记录 `approval_required`。

## `tools`

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `enabled` | string 列表 | `["subfinder", "dnsx", "httpx", "nmap", "nuclei", "katana", "ffuf", "sqlmap"]` | 暴露给规划器的工具；其他名称会被记为 `denied`。 |
| `command_timeout_seconds` | int（≥1） | `300` | 单条命令的 `subprocess.run` 超时。 |
| `max_output_chars` | int（≥500） | `20000` | 每个证据文件保存、以及观测中使用的 stdout/stderr 最大字符数。 |
| `default_wordlist` | string 或 null | `null` | `ffuf` 动作省略 `wordlist` 时注入的默认字典路径。 |

## `storage`

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `runs_dir` | string | `"runs"` | 会话目录根路径；相对路径相对当前工作目录。 |

## `report`

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `title` | string | `"ScopePlane Security Assessment Report"` | `report.md` 与 JSON 报告中的标题。 |
| `include_scope_table` | bool | `true` | Markdown 报告是否包含范围 allow/deny 表。 |
| `include_raw_evidence` | bool | `false` | 预留给后续报告扩展；原始证据始终保存在 `evidence/`。 |

## `scope`（内联）

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `allow` | string 列表 | `[]` | 允许的域名、通配子域、IP 或 CIDR；为空表示全部拒绝。 |
| `deny` | string 列表 | `[]` | 拒绝项，优先于 allow。 |

只有在未传入 `--scope` 文件且 `allow`/`deny` 非空时才使用内联范围。匹配语义见[范围与策略](scope-and-policy.md)。

## 范围文件格式

```yaml
allow:
  - "example.com"
  - "*.example.com"
  - "192.0.2.10"
  - "192.0.2.0/24"
deny:
  - "admin.example.com"
  - "169.254.169.254"
```

`allow` 与 `deny` 必须是字符串列表；其他根结构或值类型会抛出 `ConfigError`。

## 完整示例

```yaml
engagement:
  name: "acme-src-2026"
  goal: "对已授权的 SRC 范围进行外部 Web 资产测绘。"
  scope_file: "scope.yaml"

provider:
  type: "openai"
  model: "deepseek-chat"
  base_url: "https://api.deepseek.com/v1"
  api_key_env: "DEEPSEEK_API_KEY"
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
  default_wordlist: "wordlists/common.txt"

storage:
  runs_dir: "runs"

report:
  title: "ACME SRC External Assessment"
  include_scope_table: true
```

## 配置快照

创建会话时，完整的 `Settings` 对象会写入 `runs/<session-id>/settings.json`。API Key 不属于配置对象，因此不会被写入。`scopeplane resume` 与 `scopeplane report` 使用该快照，无需原始 YAML 文件。
