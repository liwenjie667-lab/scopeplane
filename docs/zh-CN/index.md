# ScopePlane 中文文档

**面向授权渗透测试、安全研究与 SRC 场景的 AI 原生、范围感知自主安全测试智能体。**

ScopePlane 将 LLM 规划器与确定性的工程护栏结合在一起：模型只提出下一步动作，ScopePlane 在执行前对工具参数进行范围校验与审批策略校验。工具输出落盘为证据，漏洞发现必须引用已存在的证据文件，每个会话都会生成可复现的 Markdown / JSON 报告。

!!! warning "仅限授权测试"
    仅对你拥有或已获得明确授权的系统使用 ScopePlane。范围守卫是工程护栏，不能替代正式授权与人工验证。

## 核心能力

| 能力 | 具体含义 |
| --- | --- |
| 默认拒绝的范围守卫 | 支持域名、通配子域、IP、CIDR；deny 规则优先；allow 为空时拒绝全部目标。 |
| 证据优先的发现 | `record_finding` 要求目标在范围内，且 `evidence_ids` 指向会话中已存在的证据文件。 |
| 审批策略 | 工具类别为 `passive`、`active`、`intrusive`、`exploit`，可对高风险类别要求人工审批；`--yes` 可在单次运行中自动批准。 |
| Dry-run | 校验参数与范围，记录完整命令为证据，跳过执行与审批提示。 |
| 模型供应商无关 | 兼容任意 OpenAI `/chat/completions` 接口，内置 `mock` 供应商用于测试与演示。 |
| 可审计会话 | 状态、配置快照、转录、发现、证据与报告保存在 `runs/<session-id>/`。 |
| 断点续跑 | 步数或时间预算耗尽后可用 `scopeplane resume` 继续。 |
| 工程化设施 | 严格类型、pytest、ruff、mypy、多版本 CI、CodeQL、Dependabot、MkDocs、Docker、Issue/PR 模板。 |

## 一次运行的流程

1. 加载 `scopeplane.yaml`，按 `--scope`、内联 `scope.allow` 或 `engagement.scope_file` 的顺序解析范围。
2. 组合目标、范围、工具目录与最近转录，生成规划提示词。
3. 让模型返回一个 JSON 动作：`run_tool`、`record_finding` 或 `finish`。
4. 用严格的 Pydantic 模型校验工具参数。
5. 用范围引擎校验每个目标。
6. 应用审批策略，然后以参数数组方式执行命令（或在 dry-run 下只记录命令）。
7. 持久化证据、转录与会话状态。
8. 结束时生成 `report.md` 与 `report.json`。

## 内置工具

| 工具 | 类别 | 输出解析 | 默认审批 |
| --- | --- | --- | --- |
| `subfinder` | passive | 行列表 | 否 |
| `dnsx` | passive | JSONL | 否 |
| `httpx` | active | JSONL | 否 |
| `nmap` | active | Nmap XML | 否 |
| `nuclei` | active | JSONL | 否 |
| `katana` | active | JSONL | 否 |
| `ffuf` | active | 行列表 | 否 |
| `sqlmap` | exploit | 行列表 | 是 |

各工具的参数、命令与示例见[内置工具](tools.md)。

## 文档导航

| 文档 | 内容 |
| --- | --- |
| [快速开始](quickstart.md) | 安装、初始化、配置供应商、dry-run、真实运行、查看报告。 |
| [架构](architecture.md) | 组件、数据流、动作协议、存储结构、设计决策。 |
| [配置](configuration.md) | 所有配置字段、供应商配置、范围优先级、默认值。 |
| [内置工具](tools.md) | 工具参数、生成命令、解析器、如何新增适配器。 |
| [范围与策略](scope-and-policy.md) | 范围语法、审批类别、证据规则、审计模型。 |
| [CLI 参考](cli-reference.md) | 所有命令、参数、退出码与示例。 |
| [FAQ](faq.md) | 常见问题与故障排查。 |

英文文档见左侧英文导航，英文 README 见仓库根目录的 `README.md`。

## 一分钟安装

```bash
git clone https://github.com/liwenjie667-lab/scopeplane.git
cd scopeplane
python -m pip install -e ".[dev]"
scopeplane demo --runs-dir runs
```

离线演示不需要 API Key，也不需要安全工具二进制。真实运行请阅读[快速开始](quickstart.md)。

## 项目状态

ScopePlane 当前版本为 **v0.1.0**（初始基础版本），采用 MIT 许可证。欢迎参与贡献，详见[快速开始](quickstart.md)与仓库根目录的 `CONTRIBUTING.md`。

## 联系方式

- GitHub：[liwenjie667-lab](https://github.com/liwenjie667-lab)
- 邮箱：liwenjie667@gmail.com
- 飞机（Telegram）：[@liwenjie667](https://t.me/liwenjie667)
- 推特（X）：[@liwenjiem](https://x.com/liwenjiem)
- 抖音：[抖音主页](https://www.douyin.com/user/self?from_tab_name=main&showSubTab=video&showTab=post)
