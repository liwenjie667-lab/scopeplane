# CLI 参考

入口：`scopeplane`（`scopeplane.cli:main`），同时支持 `python -m scopeplane`。

```bash
scopeplane --help
scopeplane <command> --help
```

## `scopeplane version`

输出版本号。

```bash
scopeplane version
# scopeplane 0.1.0
```

## `scopeplane init`

生成初始配置文件。

```bash
scopeplane init [--dir PATH] [--force]
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--dir`, `-d` | `.` | 写入 `scopeplane.yaml` 与 `scope.yaml` 的目录。 |
| `--force` | false | 覆盖已存在的文件；不加时跳过已存在文件。 |

## `scopeplane doctor`

校验配置与范围，检查供应商设置与工具可用性。

```bash
scopeplane doctor [--config PATH] [--scope PATH]
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--config`, `-c` | `scopeplane.yaml` | 配置文件。 |
| `--scope`, `-s` | 配置中的范围 | 覆盖范围文件。 |

输出内容：

- 配置 / 范围加载状态；
- 供应商类型、模型、base URL、API Key 环境变量名及其是否设置；
- 远程供应商缺少 Key 时的警告；
- 内置工具表（Tool、Category、Binary、Installed、Enabled）；
- `runs` 目录配置。

配置或范围错误时退出码为 `1`。

## `scopeplane tools list`

列出内置工具及状态。

```bash
scopeplane tools list [--config PATH]
```

列包括：Tool、Category、Binary、Installed、Enabled、Description。未指定 `--config` 时，Enabled 列使用默认配置。

## `scopeplane sessions list`

按更新时间倒序列出已保存的会话。

```bash
scopeplane sessions list [--runs-dir runs] [--json]
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--runs-dir` | `runs` | 会话子目录所在根目录。 |
| `--json` | false | 输出 JSON 数组而非表格。 |

列包括：Session、Name、Status、Steps、Findings、Dry run、Updated。无法读取的会话目录会被跳过。

## `scopeplane validate-scope`

用范围文件校验单个目标。

```bash
scopeplane validate-scope TARGET [--scope PATH]
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `TARGET` | 必需 | URL、主机名或 IP。 |
| `--scope`, `-s` | `scope.yaml` | 范围 YAML 文件。 |

示例：

```bash
scopeplane validate-scope https://api.example.com --scope scope.yaml
# ALLOW https://api.example.com — matched allow rule '*.example.com'

scopeplane validate-scope https://admin.example.com --scope scope.yaml
# DENY https://admin.example.com — target matches deny rule 'admin.example.com'
```

退出码：允许为 `0`，拒绝为 `1`，范围文件错误为 `1`。格式错误的范围规则（例如 `*.` 这类无效通配符、无效 CIDR 或含空白的规则）会在加载时被拒绝并给出明确报错。

## `scopeplane run`

启动新的 Agent 会话。

```bash
scopeplane run --config scopeplane.yaml [OPTIONS]
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--config`, `-c` | `scopeplane.yaml` | 配置文件。 |
| `--scope`, `-s` | 配置中的范围 | 覆盖范围文件。 |
| `--goal`, `-g` | 配置中的 goal | 本次会话覆盖任务目标。 |
| `--session-name`, `-n` | `session` | 会话目录名中使用的标签。 |
| `--max-steps` | 配置中的值 | 覆盖步数预算。 |
| `--dry-run` | false | 强制 dry-run（只校验并记录命令）。 |
| `--yes`, `-y` | false | 自动批准需要人工审批的动作。 |

流程：

1. 加载并校验配置；
2. 解析范围（未配置则报错，默认拒绝）；
3. 应用 CLI 覆盖项；
4. 构造 provider、工具注册表与会话存储；
5. 创建会话目录并运行规划循环；
6. 输出会话 ID、状态、步数、发现数量、摘要与报告路径。

配置 / 范围错误或供应商类型错误时退出码为 `1`。运行期间发生的会话失败（例如供应商 HTTP 错误）会记录为 `failed`，仍会生成报告。

示例：

```bash
scopeplane run --config scopeplane.yaml --dry-run --max-steps 8 --session-name recon-review
```

## `scopeplane resume`

继续一个已保存的会话。

```bash
scopeplane resume SESSION_ID [--runs-dir runs] [--max-steps N] [--yes]
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `SESSION_ID` | 必需 | `--runs-dir` 下的会话目录名。 |
| `--runs-dir` | `runs` | 会话根目录。 |
| `--max-steps` | 保持不变 | 新的总步数预算；要大于当前 `steps_used` 才有进展。 |
| `--yes`, `-y` | false | 本次恢复运行自动批准需要审批的动作。 |

恢复时读取会话的 `state.json` 与 `settings.json`，沿用状态中保存的范围，将状态重置为 `running` 后继续循环。已完成的会话不会被修改，并输出提示信息。

## `scopeplane report`

从已保存的会话生成报告。

```bash
scopeplane report SESSION_ID [--runs-dir runs] [--format markdown|json] [--output PATH]
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `SESSION_ID` | 必需 | 会话目录名。 |
| `--runs-dir` | `runs` | 会话根目录。 |
| `--format`, `-f` | `markdown` | `markdown`/`md` 或 `json`。 |
| `--output`, `-o` | stdout | 写入文件而非打印，自动创建父目录。 |

示例：

```bash
scopeplane report 20261215-001500-first-look --runs-dir runs --format markdown --output first-look.md
scopeplane report 20261215-001500-first-look --runs-dir runs --format json > first-look.json
```

## `scopeplane demo`

使用脚本化 mock 规划器运行离线 dry-run 演示。

```bash
scopeplane demo [--runs-dir runs] [--max-steps 6]
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `--runs-dir` | `runs` | 演示会话目录根路径。 |
| `--max-steps` | `6` | 演示步数预算。 |

演示使用：

- 任务名 `scopeplane-demo`；
- 供应商 `mock` / `mock-planner`；
- 开启 dry-run；
- 范围 allow 为 `example.com`、`*.example.com`，deny 为 `admin.example.com`。

演示规划一个 `subfinder` 步骤、一个 `httpx` 步骤，然后 `finish`。不执行命令、不发网络请求。

## 退出码

| 退出码 | 含义 |
| --- | --- |
| `0` | 命令成功（包括以 `max_steps_reached`、`budget_exhausted`、`failed` 结束的会话——请查看输出状态与报告）。 |
| `1` | CLI 级失败：配置/范围错误、存储错误、不支持的报告格式、供应商类型错误，或 `validate-scope` 拒绝目标。 |

## 环境变量

| 变量 | 作用 |
| --- | --- |
| `provider.api_key_env` 指定名称的变量（如 `OPENAI_API_KEY`） | 供应商 API Key，在请求时读取。 |
| `NO_COLOR` / `TERM` | 影响 Rich 终端输出的标准环境变量。 |

v0.1.0 不读取其他 ScopePlane 专用环境变量。
