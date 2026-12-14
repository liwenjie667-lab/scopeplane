# Built-in Tools

ScopePlane tools are adapters around external binaries. Every adapter has:

- a **strict Pydantic argument model** (`extra="forbid"`, validators for hosts/URLs/patterns),
- a **category** (`passive`, `active`, `intrusive`, `exploit`) used by the approval policy,
- a **target extractor** used by the scope guard,
- a **command builder** returning an argument list (no shell),
- an optional **output parser** that turns stdout into structured JSON.

Commands are executed with `subprocess.run(command, capture_output=True, text=True, timeout=..., check=False)`. Binaries must be installed and available on `PATH` for real executions. In `--dry-run` mode, the command is built and validated without requiring the binary.

## Summary

| Tool | Category | Binary | Parser | Approval by default |
| --- | --- | --- | --- | --- |
| `subfinder` | passive | `subfinder` | line list | no |
| `dnsx` | passive | `dnsx` | JSONL | no |
| `httpx` | active | `httpx` | JSONL | no |
| `nmap` | active | `nmap` | Nmap XML | no |
| `nuclei` | active | `nuclei` | JSONL | no |
| `katana` | active | `katana` | JSONL | no |
| `ffuf` | active | `ffuf` | line list | no |
| `sqlmap` | exploit | `sqlmap` | line list | **yes** |

List current availability and enabled state:

```bash
scopeplane tools list --config scopeplane.yaml
```

## `subfinder`

Passive subdomain enumeration.

| Argument | Type | Required | Default | Validation |
| --- | --- | --- | --- | --- |
| `domain` | string | yes | — | Valid hostname/IP; no whitespace; cannot start with `-`. |

Generated command:

```text
subfinder -d <domain> -silent
```

Scope target: `domain`. Parser: non-empty output lines.

## `dnsx`

DNS record resolution with dnsx JSONL output.

| Argument | Type | Required | Default | Validation |
| --- | --- | --- | --- | --- |
| `domain` | string | yes | — | Valid hostname/IP; no whitespace; cannot start with `-`. |
| `record_types` | string | no | `a,aaaa,cname` | Comma-separated subset of `a,aaaa,cname,mx,ns,txt,soa,srv,ptr`; normalized to lowercase. |

Generated command:

```text
dnsx -d <domain> -silent -json [-<record_type> ...]
```

Scope target: `domain`. Parser: JSONL objects.

## `httpx`

HTTP probing with status code, title, and technology detection.

| Argument | Type | Required | Default | Validation |
| --- | --- | --- | --- | --- |
| `url` | string | yes | — | `http://` or `https://`; valid host; no whitespace/control characters. |
| `status_code` | bool | no | `true` | Adds `-status-code`. |
| `title` | bool | no | `true` | Adds `-title`. |
| `tech_detect` | bool | no | `true` | Adds `-tech-detect`. |

Generated command:

```text
httpx -u <url> -json -silent [-status-code] [-title] [-tech-detect]
```

Scope target: `url`. Parser: JSON lines starting with `{` are decoded into a list of objects; non-JSON lines are ignored.

## `nmap`

Port and service discovery with XML output.

| Argument | Type | Required | Default | Validation |
| --- | --- | --- | --- | --- |
| `target` | string | yes | — | Valid hostname/IP; cannot start with `-`. |
| `ports` | string or null | no | `null` | Pattern `^[0-9]+(?:[-,][0-9]+)*$` (e.g. `80,443`, `1-1000`). |
| `top_ports` | int or null | no | `null` | 1–65535. Used only when `ports` is absent. |
| `service_detection` | bool | no | `true` | Adds `-sV`. |

Generated command:

```text
nmap -Pn [-sV] [-p <ports> | --top-ports <n>] -oX - <target>
```

Scope target: `target`. Parser: Nmap XML `<host>` and `<port>` elements become records:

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

Malformed XML yields `[]` while raw output remains in the evidence file.

## `nuclei`

Template-based vulnerability scanning with JSONL output.

| Argument | Type | Required | Default | Validation |
| --- | --- | --- | --- | --- |
| `target` | string | yes | — | `http://` or `https://` URL; valid host. |
| `severity` | string | no | `info,low,medium,high,critical` | Comma-separated subset of `info,low,medium,high,critical`; normalized to lowercase. |
| `tags` | string or null | no | `null` | `[A-Za-z0-9_,-]{1,200}`. |

Generated command:

```text
nuclei -u <target> -jsonl -silent -nc -severity <severity> [-tags <tags>]
```

Scope target: `target`. Parser: JSONL objects.

!!! note
    `nuclei` is an `active` tool. Depending on your rules of engagement, move `active` into `approvals.required_for` or run with `--dry-run` first.

## `katana`

Web crawling and endpoint discovery with Katana JSONL output.

| Argument | Type | Required | Default | Validation |
| --- | --- | --- | --- | --- |
| `url` | string | yes | — | `http://` or `https://` URL; valid host; no whitespace/control characters. |
| `depth` | int | no | `2` | 1–5. Adds `-d <depth>`. |
| `js_crawl` | bool | no | `false` | Adds `-jc`. |

Generated command:

```text
katana -u <url> -silent -jsonl -d <depth> [-jc]
```

Scope target: `url`. Parser: JSONL objects.

## `ffuf`

Content discovery against a URL containing the `FUZZ` keyword.

| Argument | Type | Required | Default | Validation |
| --- | --- | --- | --- | --- |
| `url` | string | yes | — | `http://` or `https://`; must contain `FUZZ`; valid host; no whitespace. |
| `wordlist` | string or null | conditional | `null` | Non-empty path without control characters. Required by the command builder unless `tools.default_wordlist` fills it in. |
| `match_codes` | string | no | `200,204,301,302,307,401,403` | Comma-separated three-digit status codes. |

Generated command:

```text
ffuf -u <url> -w <wordlist> -mc <match_codes> -s
```

Scope target: URL host (parse ignores `FUZZ` in the path). Parser: non-empty lines.

Example planner action:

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

If `args.wordlist` is omitted and `tools.default_wordlist` is configured, the agent injects the default before validation.

## `sqlmap`

SQL injection verification against a single URL. This tool is in the **`exploit`** category and requires approval under the default policy outside dry-run.

| Argument | Type | Required | Default | Validation |
| --- | --- | --- | --- | --- |
| `url` | string | yes | — | `http://` or `https://`; must contain `?`; valid host; no whitespace. |
| `batch` | bool | no | `true` | Adds `--batch`. |
| `level` | int | no | `1` | 1–3. |
| `risk` | int | no | `1` | 1–2. |
| `technique` | string or null | no | `null` | `^[A-Za-z]{1,10}$` (e.g. `BEU`). |

Generated command:

```text
sqlmap -u <url> [--batch] --level <level> --risk <risk> [--technique <technique>]
```

Scope target: `url`. Parser: non-empty lines.

## Adding a new tool adapter

1. Add a Pydantic argument model with `ConfigDict(extra="forbid")` and validators. Reject whitespace/control characters and option-like values where appropriate.
2. Subclass `BaseTool` with `name`, `description`, `binary`, `category`, `args_model`, plus `targets()`, `build_command()`, and optionally `parse()`.
3. Register the tool in `build_default_registry()` in `src/scopeplane/tools.py`.
4. If it should be enabled by default, add its name to `ToolsSettings.enabled` in `src/scopeplane/config.py`.
5. Add tests in `tests/test_tools.py` for valid commands, invalid arguments, targets, and parsers.
6. Update `docs/tools.md`, `docs/zh-CN/tools.md`, both READMEs, and `CHANGELOG.md`.

Minimal example:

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
    Do not add a generic unrestricted shell tool. Scope validation needs explicit target extraction, and command construction must stay in argument-array form.
