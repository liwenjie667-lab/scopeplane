# 内置工具

ScopePlane 的工具是对外部二进制的适配器。每个适配器包含：

- **严格的 Pydantic 参数模型**（`extra="forbid"`，对 host / URL / 模式做校验）；
- **类别**（`passive`、`active`、`intrusive`、`exploit`），用于审批策略；
- **目标提取器**，供范围守卫使用；
- **命令构造器**，返回参数数组（不经过 shell）；
- 可选的**输出解析器**，把 stdout 转为结构化 JSON。

命令通过 `subprocess.run(command, capture_output=True, text=True, timeout=..., check=False)` 执行。真实执行要求二进制已安装且在 `PATH` 中；`--dry-run` 模式只构造并校验命令，不要求安装二进制。

## 总览

| 工具 | 类别 | 二进制 | 解析器 | 默认审批 |
| --- | --- | --- | --- | --- |
| `subfinder` | passive | `subfinder` | 行列表 | 否 |
| `dnsx` | passive | `dnsx` | JSONL | 否 |
| `httpx` | active | `httpx` | JSONL | 否 |
| `nmap` | active | `nmap` | Nmap XML | 否 |
| `nuclei` | active | `nuclei` | JSONL | 否 |
| `katana` | active | `katana` | JSONL | 否 |
| `ffuf` | active | `ffuf` | 行列表 | 否 |
| `sqlmap` | exploit | `sqlmap` | 行列表 | **是** |

查看当前可用性与启用状态：

```bash
scopeplane tools list --config scopeplane.yaml
```

## `subfinder`

被动子域枚举。

| 参数 | 类型 | 必需 | 默认值 | 校验 |
| --- | --- | --- | --- | --- |
| `domain` | string | 是 | — | 合法 hostname / IP；无空白；不能以 `-` 开头。 |

生成命令：

```text
subfinder -d <domain> -silent
```

范围目标：`domain`。解析器：非空输出行。

## `dnsx`

使用 dnsx 做 DNS 记录解析，JSONL 输出。

| 参数 | 类型 | 必需 | 默认值 | 校验 |
| --- | --- | --- | --- | --- |
| `domain` | string | 是 | — | 合法 hostname / IP；无空白；不能以 `-` 开头。 |
| `record_types` | string | 否 | `a,aaaa,cname` | `a,aaaa,cname,mx,ns,txt,soa,srv,ptr` 的逗号分隔子集，统一小写。 |

生成命令：

```text
dnsx -d <domain> -silent -json [-<record_type> ...]
```

范围目标：`domain`。解析器：JSONL 对象。

## `httpx`

HTTP 探测，包含状态码、标题与技术识别。

| 参数 | 类型 | 必需 | 默认值 | 校验 |
| --- | --- | --- | --- | --- |
| `url` | string | 是 | — | `http://` 或 `https://`；host 合法；无空白/控制字符。 |
| `status_code` | bool | 否 | `true` | 添加 `-status-code`。 |
| `title` | bool | 否 | `true` | 添加 `-title`。 |
| `tech_detect` | bool | 否 | `true` | 添加 `-tech-detect`。 |

生成命令：

```text
httpx -u <url> -json -silent [-status-code] [-title] [-tech-detect]
```

范围目标：`url`。解析器：以 `{` 开头的 JSON 行解码为对象列表，非 JSON 行忽略。

## `nmap`

端口与服务发现，输出 XML。

| 参数 | 类型 | 必需 | 默认值 | 校验 |
| --- | --- | --- | --- | --- |
| `target` | string | 是 | — | 合法 hostname / IP；不能以 `-` 开头。 |
| `ports` | string 或 null | 否 | `null` | 模式 `^[0-9]+(?:[-,][0-9]+)*$`（如 `80,443`、`1-1000`）。 |
| `top_ports` | int 或 null | 否 | `null` | 1–65535；仅在 `ports` 为空时使用。 |
| `service_detection` | bool | 否 | `true` | 添加 `-sV`。 |

生成命令：

```text
nmap -Pn [-sV] [-p <ports> | --top-ports <n>] -oX - <target>
```

范围目标：`target`。解析器：把 Nmap XML 的 `<host>` / `<port>` 元素归一化为：

```json
{
  "host": "192.0.2.10",
  "port": 443,
  "protocol": "tcp",
  "state": "open",
  "service": "https",
  "product": "nginx",
  "version": "1.24"
}
```

XML 解析失败时返回 `[]`，原始输出仍保存在证据文件中。

## `nuclei`

基于模板的漏洞扫描，JSONL 输出。

| 参数 | 类型 | 必需 | 默认值 | 校验 |
| --- | --- | --- | --- | --- |
| `target` | string | 是 | — | `http://` 或 `https://` URL；host 合法。 |
| `severity` | string | 否 | `info,low,medium,high,critical` | `info/low/medium/high/critical` 的逗号分隔子集，统一小写。 |
| `tags` | string 或 null | 否 | `null` | `[A-Za-z0-9_,-]{1,200}`。 |

生成命令：

```text
nuclei -u <target> -jsonl -silent -nc -severity <severity> [-tags <tags>]
```

范围目标：`target`。解析器：JSONL 对象。

!!! note
    `nuclei` 属于 `active` 类别。根据实际授权范围，可把 `active` 加入 `approvals.required_for`，或先使用 `--dry-run`。

## `katana`

使用 Katana 抓取网站并发现端点，JSONL 输出。

| 参数 | 类型 | 必需 | 默认值 | 校验 |
| --- | --- | --- | --- | --- |
| `url` | string | 是 | — | `http://` 或 `https://` URL；host 合法；无空白/控制字符。 |
| `depth` | int | 否 | `2` | 1–5；添加 `-d <depth>`。 |
| `js_crawl` | bool | 否 | `false` | 添加 `-jc`。 |

生成命令：

```text
katana -u <url> -silent -jsonl -d <depth> [-jc]
```

范围目标：`url`。解析器：JSONL 对象。

## `ffuf`

针对包含 `FUZZ` 的 URL 做内容发现。

| 参数 | 类型 | 必需 | 默认值 | 校验 |
| --- | --- | --- | --- | --- |
| `url` | string | 是 | — | `http://` 或 `https://`；必须包含 `FUZZ`；host 合法；无空白。 |
| `wordlist` | string 或 null | 条件必需 | `null` | 非空路径，不含控制字符；未提供时要求配置 `tools.default_wordlist`。 |
| `match_codes` | string | 否 | `200,204,301,302,307,401,403` | 逗号分隔的三位状态码。 |

生成命令：

```text
ffuf -u <url> -w <wordlist> -mc <match_codes> -s
```

范围目标：URL host（路径中的 `FUZZ` 不影响解析）。解析器：非空行。

调用示例：

```json
{
  "action": "run_tool",
  "tool": "ffuf",
  "args": {
    "url": "https://app.example.com/FUZZ",
    "wordlist": "wordlists/common.txt"
  }
}
```

若 `args.wordlist` 省略且配置了 `tools.default_wordlist`，Agent 会在校验前注入默认值。

## `sqlmap`

针对单个 URL 的 SQL 注入验证。该工具属于 **`exploit`** 类别，默认策略下在非 dry-run 时需要人工审批。

| 参数 | 类型 | 必需 | 默认值 | 校验 |
| --- | --- | --- | --- | --- |
| `url` | string | 是 | — | `http://` 或 `https://`；必须包含 `?`；host 合法；无空白。 |
| `batch` | bool | 否 | `true` | 添加 `--batch`。 |
| `level` | int | 否 | `1` | 1–3。 |
| `risk` | int | 否 | `1` | 1–2。 |
| `technique` | string 或 null | 否 | `null` | `^[A-Za-z]{1,10}$`（如 `BEU`）。 |

生成命令：

```text
sqlmap -u <url> [--batch] --level <level> --risk <risk> [--technique <technique>]
```

范围目标：`url`。解析器：非空行。

## 新增工具适配器

1. 添加 `ConfigDict(extra="forbid")` 的 Pydantic 参数模型与校验器，拒绝空白/控制字符及可能的选项注入。
2. 继承 `BaseTool`，定义 `name`、`description`、`binary`、`category`、`args_model`，实现 `targets()`、`build_command()`，可选实现 `parse()`。
3. 在 `src/scopeplane/tools.py` 的 `build_default_registry()` 中注册。
4. 如需默认启用，把名称加入 `src/scopeplane/config.py` 的 `ToolsSettings.enabled`。
5. 在 `tests/test_tools.py` 增加命令构造、非法参数、目标提取与解析器测试。
6. 更新 `docs/tools.md`、`docs/zh-CN/tools.md`、两份 README 与 `CHANGELOG.md`。

最小示例：

```python
from pydantic import BaseModel, ConfigDict, field_validator

from scopeplane.models import ToolCategory
from scopeplane.tools import BaseTool, _clean_url


class ExampleArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str

    @field_validator("url")
    @classmethod
    def _check_url(cls, value: str) -> str:
        return _clean_url(value)


class ExampleTool(BaseTool):
    name = "example"
    description = "Example adapter."
    binary = "example"
    category = ToolCategory.active
    args_model = ExampleArgs

    def targets(self, args: ExampleArgs) -> list[str]:
        return [args.url]

    def build_command(self, args: ExampleArgs) -> list[str]:
        return ["example", "--url", args.url]
```

!!! warning
    不要添加通用的无限制 shell 工具。范围校验需要明确的目标提取，命令构造必须保持参数数组形式。
