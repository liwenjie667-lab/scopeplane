"""Built-in tool adapters: strict argument models, command builders and parsers."""

from __future__ import annotations

import ipaddress
import json
import re
import shutil
import xml.etree.ElementTree as ET
from abc import ABC
from collections.abc import Iterable
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .models import ToolCategory
from .scope import extract_host

_HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)[A-Za-z0-9]"
    r"(?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$"
)
_SEVERITIES = {"info", "low", "medium", "high", "critical"}


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


def _is_valid_host(value: str) -> bool:
    if _is_ip(value):
        return True
    return bool(_HOSTNAME_RE.fullmatch(value))


def _clean_host(value: str) -> str:
    value = value.strip()
    if not _is_valid_host(value) or value.startswith("-"):
        raise ValueError("target must be a valid hostname or IP address")
    return value


def _clean_url(value: str, *, require_query: bool = False, require_fuzz: bool = False) -> str:
    value = value.strip()
    if not value.startswith(("http://", "https://")):
        raise ValueError("URL must start with http:// or https://")
    if len(value) > 2048:
        raise ValueError("URL is too long")
    if any(ch.isspace() for ch in value) or "\x00" in value:
        raise ValueError("URL contains whitespace or control characters")
    if require_query and "?" not in value:
        raise ValueError("URL must include a query string for sqlmap")
    if require_fuzz and "FUZZ" not in value:
        raise ValueError("URL must contain the FUZZ placeholder for ffuf")
    host = extract_host(value)
    if not host or not _is_valid_host(host):
        raise ValueError("URL host is not a valid hostname or IP address")
    return value


def _clean_path(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("path is empty")
    if len(value) > 1024:
        raise ValueError("path is too long")
    if any(ord(ch) < 32 for ch in value):
        raise ValueError("path contains control characters")
    return value


def parse_lines(stdout: str) -> list[str]:
    return [line.strip() for line in stdout.splitlines() if line.strip()]


def parse_json_lines(stdout: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for line in stdout.splitlines():
        candidate = line.strip()
        if not candidate.startswith("{"):
            continue
        try:
            obj = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            items.append(obj)
    return items


def parse_nmap_xml(stdout: str) -> list[dict[str, Any]]:
    try:
        root = ET.fromstring(stdout)
    except ET.ParseError:
        return []
    results: list[dict[str, Any]] = []
    for host in root.findall(".//host"):
        address_el = host.find("address")
        address = address_el.get("addr") if address_el is not None else None
        for port in host.findall(".//port"):
            state_el = port.find("state")
            service_el = port.find("service")
            port_id = port.get("portid") or "0"
            results.append(
                {
                    "host": address,
                    "port": int(port_id) if port_id.isdigit() else 0,
                    "protocol": port.get("protocol"),
                    "state": state_el.get("state") if state_el is not None else None,
                    "service": service_el.get("name") if service_el is not None else None,
                    "product": service_el.get("product") if service_el is not None else None,
                    "version": service_el.get("version") if service_el is not None else None,
                }
            )
    return results


class BaseTool(ABC):
    name: ClassVar[str]
    description: ClassVar[str]
    binary: ClassVar[str]
    category: ClassVar[ToolCategory]
    args_model: ClassVar[type[BaseModel]]

    def validate_args(self, args: dict[str, Any]) -> Any:
        return self.args_model.model_validate(args)

    def targets(self, args: Any) -> list[str]:
        raise NotImplementedError

    def build_command(self, args: Any) -> list[str]:
        raise NotImplementedError

    def parse(self, stdout: str) -> Any:
        return parse_lines(stdout)

    def available(self) -> bool:
        return shutil.which(self.binary) is not None

    def schema(self) -> dict[str, Any]:
        return self.args_model.model_json_schema()

    def catalog_entry(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "category": self.category.value,
            "binary": self.binary,
            "args_schema": self.schema(),
        }


class SubfinderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: str = Field(min_length=1, max_length=253)

    @field_validator("domain")
    @classmethod
    def _check_domain(cls, value: str) -> str:
        return _clean_host(value)


class SubfinderTool(BaseTool):
    name = "subfinder"
    description = "Passive subdomain enumeration with subfinder."
    binary = "subfinder"
    category = ToolCategory.passive
    args_model = SubfinderArgs

    def targets(self, args: SubfinderArgs) -> list[str]:
        return [args.domain]

    def build_command(self, args: SubfinderArgs) -> list[str]:
        return ["subfinder", "-d", args.domain, "-silent"]


_DNS_RECORD_TYPES = {"a", "aaaa", "cname", "mx", "ns", "txt", "soa", "srv", "ptr"}


class DnsxArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: str = Field(min_length=1, max_length=253)
    record_types: str = "a,aaaa,cname"

    @field_validator("domain")
    @classmethod
    def _check_domain(cls, value: str) -> str:
        return _clean_host(value)

    @field_validator("record_types")
    @classmethod
    def _check_record_types(cls, value: str) -> str:
        parts = [part.strip().lower() for part in value.split(",") if part.strip()]
        if not parts or any(part not in _DNS_RECORD_TYPES for part in parts):
            supported = "/".join(sorted(_DNS_RECORD_TYPES))
            raise ValueError(f"record_types must be a comma-separated subset of {supported}")
        return ",".join(dict.fromkeys(parts))


class DnsxTool(BaseTool):
    name = "dnsx"
    description = "DNS record resolution with dnsx (A/AAAA/CNAME and more)."
    binary = "dnsx"
    category = ToolCategory.passive
    args_model = DnsxArgs

    def targets(self, args: DnsxArgs) -> list[str]:
        return [args.domain]

    def build_command(self, args: DnsxArgs) -> list[str]:
        command = ["dnsx", "-d", args.domain, "-silent", "-json"]
        command.extend(f"-{record_type}" for record_type in args.record_types.split(","))
        return command

    def parse(self, stdout: str) -> Any:
        return parse_json_lines(stdout)


class HttpxArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=8, max_length=2048)
    tech_detect: bool = True
    status_code: bool = True
    title: bool = True

    @field_validator("url")
    @classmethod
    def _check_url(cls, value: str) -> str:
        return _clean_url(value)


class HttpxTool(BaseTool):
    name = "httpx"
    description = "HTTP probing: status code, page title and technology detection."
    binary = "httpx"
    category = ToolCategory.active
    args_model = HttpxArgs

    def targets(self, args: HttpxArgs) -> list[str]:
        return [args.url]

    def build_command(self, args: HttpxArgs) -> list[str]:
        command = ["httpx", "-u", args.url, "-json", "-silent"]
        if args.status_code:
            command.append("-status-code")
        if args.title:
            command.append("-title")
        if args.tech_detect:
            command.append("-tech-detect")
        return command

    def parse(self, stdout: str) -> Any:
        return parse_json_lines(stdout)


class NmapArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target: str = Field(min_length=1, max_length=253)
    ports: str | None = Field(default=None, pattern=r"^[0-9]+(?:[-,][0-9]+)*$")
    top_ports: int | None = Field(default=None, ge=1, le=65535)
    service_detection: bool = True

    @field_validator("target")
    @classmethod
    def _check_target(cls, value: str) -> str:
        return _clean_host(value)


class NmapTool(BaseTool):
    name = "nmap"
    description = "Port and service discovery with Nmap XML output."
    binary = "nmap"
    category = ToolCategory.active
    args_model = NmapArgs

    def targets(self, args: NmapArgs) -> list[str]:
        return [args.target]

    def build_command(self, args: NmapArgs) -> list[str]:
        command = ["nmap", "-Pn"]
        if args.service_detection:
            command.append("-sV")
        if args.ports:
            command.extend(["-p", args.ports])
        elif args.top_ports is not None:
            command.extend(["--top-ports", str(args.top_ports)])
        command.extend(["-oX", "-", args.target])
        return command

    def parse(self, stdout: str) -> Any:
        return parse_nmap_xml(stdout)


class NucleiArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target: str = Field(min_length=8, max_length=2048)
    severity: str = "info,low,medium,high,critical"
    tags: str | None = Field(default=None, max_length=200)

    @field_validator("target")
    @classmethod
    def _check_target(cls, value: str) -> str:
        return _clean_url(value)

    @field_validator("severity")
    @classmethod
    def _check_severity(cls, value: str) -> str:
        parts = [part.strip().lower() for part in value.split(",") if part.strip()]
        if not parts or any(part not in _SEVERITIES for part in parts):
            raise ValueError(
                "severity must be a comma-separated list of info/low/medium/high/critical"
            )
        return ",".join(parts)

    @field_validator("tags")
    @classmethod
    def _check_tags(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not re.fullmatch(r"[A-Za-z0-9_,-]{1,200}", value):
            raise ValueError(
                "tags must contain only letters, digits, underscores, commas and hyphens"
            )
        return value


class NucleiTool(BaseTool):
    name = "nuclei"
    description = "Template-based vulnerability scanning with Nuclei JSONL output."
    binary = "nuclei"
    category = ToolCategory.active
    args_model = NucleiArgs

    def targets(self, args: NucleiArgs) -> list[str]:
        return [args.target]

    def build_command(self, args: NucleiArgs) -> list[str]:
        command = [
            "nuclei",
            "-u",
            args.target,
            "-jsonl",
            "-silent",
            "-nc",
            "-severity",
            args.severity,
        ]
        if args.tags:
            command.extend(["-tags", args.tags])
        return command

    def parse(self, stdout: str) -> Any:
        return parse_json_lines(stdout)


class KatanaArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=8, max_length=2048)
    depth: int = Field(default=2, ge=1, le=5)
    js_crawl: bool = False

    @field_validator("url")
    @classmethod
    def _check_url(cls, value: str) -> str:
        return _clean_url(value)


class KatanaTool(BaseTool):
    name = "katana"
    description = "Web crawling and endpoint discovery with Katana JSONL output."
    binary = "katana"
    category = ToolCategory.active
    args_model = KatanaArgs

    def targets(self, args: KatanaArgs) -> list[str]:
        return [args.url]

    def build_command(self, args: KatanaArgs) -> list[str]:
        command = ["katana", "-u", args.url, "-silent", "-jsonl", "-d", str(args.depth)]
        if args.js_crawl:
            command.append("-jc")
        return command

    def parse(self, stdout: str) -> Any:
        return parse_json_lines(stdout)


class FfufArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=8, max_length=2048)
    wordlist: str | None = Field(default=None, max_length=1024)
    match_codes: str = "200,204,301,302,307,401,403"

    @field_validator("url")
    @classmethod
    def _check_url(cls, value: str) -> str:
        return _clean_url(value, require_fuzz=True)

    @field_validator("wordlist")
    @classmethod
    def _check_wordlist(cls, value: str | None) -> str | None:
        return None if value is None else _clean_path(value)

    @field_validator("match_codes")
    @classmethod
    def _check_codes(cls, value: str) -> str:
        value = value.strip()
        if not re.fullmatch(r"[0-9]{3}(?:,[0-9]{3})*", value):
            raise ValueError("match_codes must be comma-separated HTTP status codes")
        return value


class FfufTool(BaseTool):
    name = "ffuf"
    description = "Content discovery against a URL containing the FUZZ keyword."
    binary = "ffuf"
    category = ToolCategory.active
    args_model = FfufArgs

    def targets(self, args: FfufArgs) -> list[str]:
        return [args.url]

    def build_command(self, args: FfufArgs) -> list[str]:
        if not args.wordlist:
            raise ValueError("ffuf requires a wordlist argument")
        return [
            "ffuf",
            "-u",
            args.url,
            "-w",
            args.wordlist,
            "-mc",
            args.match_codes,
            "-s",
        ]


class SqlmapArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=10, max_length=2048)
    batch: bool = True
    level: int = Field(default=1, ge=1, le=3)
    risk: int = Field(default=1, ge=1, le=2)
    technique: str | None = Field(default=None, pattern=r"^[A-Za-z]{1,10}$")

    @field_validator("url")
    @classmethod
    def _check_url(cls, value: str) -> str:
        return _clean_url(value, require_query=True)


class SqlmapTool(BaseTool):
    name = "sqlmap"
    description = "SQL injection verification against a single URL (exploit category)."
    binary = "sqlmap"
    category = ToolCategory.exploit
    args_model = SqlmapArgs

    def targets(self, args: SqlmapArgs) -> list[str]:
        return [args.url]

    def build_command(self, args: SqlmapArgs) -> list[str]:
        command = ["sqlmap", "-u", args.url]
        if args.batch:
            command.append("--batch")
        command.extend(["--level", str(args.level), "--risk", str(args.risk)])
        if args.technique:
            command.extend(["--technique", args.technique])
        return command


class ToolRegistry:
    """A simple name -> tool registry."""

    def __init__(self, tools: Iterable[BaseTool] | None = None) -> None:
        self._tools: dict[str, BaseTool] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name.lower()] = tool

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name.strip().lower())

    def names(self) -> list[str]:
        return sorted(self._tools)

    def all(self) -> list[BaseTool]:
        return [self._tools[name] for name in sorted(self._tools)]

    def enabled(self, enabled_names: Iterable[str]) -> list[BaseTool]:
        names = {name.strip().lower() for name in enabled_names}
        return [tool for tool in self.all() if tool.name.lower() in names]

    def catalog(self, enabled_names: Iterable[str]) -> list[dict[str, Any]]:
        return [tool.catalog_entry() for tool in self.enabled(enabled_names)]


def build_default_registry() -> ToolRegistry:
    """Return a registry pre-populated with all built-in tools."""

    return ToolRegistry(
        [
            SubfinderTool(),
            DnsxTool(),
            HttpxTool(),
            NmapTool(),
            NucleiTool(),
            KatanaTool(),
            FfufTool(),
            SqlmapTool(),
        ]
    )
