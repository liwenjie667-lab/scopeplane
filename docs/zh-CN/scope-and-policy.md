# 范围与策略

ScopePlane 的核心原则：**模型负责提案，确定性代码决定是否放行**。本文说明范围语法、审批策略、dry-run 行为与证据规则。

## 范围语法

范围 allow / deny 支持以下形式：

| 形式 | 示例 | 匹配规则 |
| --- | --- | --- |
| 精确域名 | `example.com` | 只匹配 `example.com`（任意端口/路径/协议）。 |
| 通配子域 | `*.example.com` | 匹配 `api.example.com`、`a.b.example.com` 等子域，**不包含根域** `example.com`。 |
| IP 地址 | `192.0.2.10` | 只匹配该 IPv4 / IPv6 地址。 |
| CIDR 网段 | `192.0.2.0/24` | 匹配网段内任意 IP。 |
| URL | `https://app.example.com/login` | 构造范围时归约为 host（`app.example.com`）。 |

匹配不区分大小写并去除尾部点号；规则在 `Scope` 实例化时统一规范化。

## 匹配算法

对每个目标调用 `Scope.validate(target)`：

1. 从 URL（`https://host:port/path`）、`host:port/path` 或裸主机/IP 中提取 host；空或无法解析的目标直接拒绝。
2. 先检查 **deny** 规则；命中则返回 `allowed=false`，`matched` 为对应 deny 规则。
3. 若 **allow** 列表为空，拒绝并提示 `scope has no allow rules (default deny)`。
4. 按顺序检查 allow 规则，第一个命中的规则放行。
5. 否则拒绝并提示 `target is outside the configured allow list`。

示例：`allow: ["example.com", "*.example.com", "192.0.2.0/24"]`，`deny: ["admin.example.com"]`

| 目标 | 结果 | 原因 |
| --- | --- | --- |
| `example.com` | 允许 | 命中 `example.com` |
| `https://api.example.com:8443/v1` | 允许 | 命中 `*.example.com` |
| `192.0.2.55` | 允许 | 命中 CIDR |
| `https://admin.example.com` | 拒绝 | 命中 deny 规则 |
| `https://example.com.evil.net` | 拒绝 | allow 之外 |
| `https://admin.example.com.evil.net` | 拒绝 | allow 之外 |
| `192.0.3.1` | 拒绝 | allow 之外 |

`allow: ["*.example.com"]` 不包含根域 `example.com`；需要时请显式添加根域。

## 范围校验的位置

范围在两处强制执行：

1. **工具执行前**：参数校验后，`tool.targets(args)` 提取目标并逐个校验。任一目标在范围外时，步骤记为 `scope_denied`；不构造命令、不请求审批、不写证据、不启动子进程。
2. **接受发现前**：finding 的 `target` 经过同一引擎校验，范围外的发现记为 `scope_denied`，不会写入发现列表。

只有被放行的工具步骤（dry-run 或真实执行）才会生成证据 ID；被拒绝的动作不产生证据，规划器无法引用。

## 范围的解析顺序

1. `--scope PATH` 命令行参数；
2. 配置内联 `scope.allow` / `scope.deny`（任一非空）；
3. `engagement.scope_file`（相对配置文件目录）；
4. 都没有时 CLI 以配置错误退出。

解析后的范围会写入会话状态（`scope_allow` / `scope_deny`）与报告。

## 审批策略

工具分为四类：

| 类别 | 示例 | 默认是否审批 |
| --- | --- | --- |
| `passive` | `subfinder`、`dnsx` | 否 |
| `active` | `httpx`、`nmap`、`nuclei`、`katana`、`ffuf` | 否 |
| `intrusive` | （内置工具暂无） | 是 |
| `exploit` | `sqlmap` | 是 |

`approvals.required_for` 控制哪些类别需要人工审批。策略在**范围校验之后、执行之前**评估。

需要审批时的行为：

- **Dry-run**：不执行命令，因此不弹审批；转录中记录 `"approval_required": true`，状态为 `dry_run`。
- **普通运行且 `auto_approve: false`**：CLI 打印工具、类别与带引号的命令，并询问 `Execute this action? [y/N]`（默认否）。在程序化调用中没有回调，或回调返回 false 时，步骤记为 `approval_denied`。
- **`--yes` 或 `approvals.auto_approve: true`**：自动批准，转录中记录 `"approved_by": "auto"`（人工批准记录为 `"human"`）。仅在已获授权的预批准范围中使用。

审批决定会进入转录审计记录。

## Dry-run

dry-run 面向计划审查与 CI：

- 校验参数、范围与审批元数据；
- 将完整的命令参数数组写入 `evidence/ev-XXXX.json`，`"status": "dry_run"`；
- 不要求工具二进制存在；
- 不启动进程、工具不发起网络请求、不出现审批提示。

dry-run 证据是包含命令与参数的占位文件；报告会标明会话为 dry-run。

## 证据规则

`Agent._record_finding` 强制证据优先：

1. `finding.evidence_ids` 必须是非空字符串列表；
2. 每个证据 ID 必须对应 `runs/<session-id>/evidence/<id>.json` 文件；
3. finding 的 target 必须在范围内；
4. finding 必须通过 `Finding` 模型校验（`title`、`target`、`description` 必需；`severity` 默认 `info`；`confidence` 在 0–1 之间）。

被接受的发现按顺序编号（`F-001`……），追加到 `findings.jsonl` 与会话状态；被拒绝的尝试留在转录中（`invalid_finding` 或 `scope_denied`），方便审查模型尝试了什么。

证据文件包含：

- `id`、`tool`、`args`、`command`；
- `status`、`exit_code`、`duration_ms`、`started_at`；
- 截断后的 `stdout` / `stderr`；
- `parsed` 结构化解析结果（对有解析器的工具）；
- dry-run 占位证据包含 `dry_run: true`。

## 审计记录

每个规划步骤都会生成转录条目，例如：

```json
{
  "step": 2,
  "action": "run_tool",
  "thought": "Probe the main application over HTTP.",
  "tool": "httpx",
  "args": {"url": "https://app.example.com"},
  "targets": ["https://app.example.com"],
  "command": ["httpx", "-u", "https://app.example.com", "-json", "-silent", "-status-code", "-title", "-tech-detect"],
  "approval_required": false,
  "status": "dry_run",
  "evidence_id": "ev-0002",
  "observation": "[dry-run] httpx ... (evidence: evidence/ev-0002.json)"
}
```

发现、拒绝、非法参数、非法模型响应与供应商错误都会被记录。

## 操作者清单

- allow 列表尽量保持最小授权范围。
- 高风险资产（管理后台、元数据地址、内网网段）不在测试范围时放入 `deny`。
- 先用 `--dry-run`，阅读转录后再真实执行。
- 除非任务明确预批准了相关工具类别，否则保持 `auto_approve: false`。
- 对外发送发现前人工确认。
- 将 `runs/` 视为敏感的任务数据。

## 局限

- 范围校验基于 host。工具跟随重定向跳到其他 host，或工具自身访问第三方服务，不在拦截范围内；网络层控制仍由操作者负责。
- `subfinder` 等工具可能返回第三方或范围外的结果；ScopePlane 校验的是被规划的工具目标，而不是输出中的每个 host。规划器在后续针对新目标发起工具调用时仍会经过范围校验，范围外调用会被拦截。
- 提示词不是安全边界；真正的边界是 `agent.py`、`scope.py`、`tools.py`、`policy.py` 中的确定性检查。
