import pytest
from pydantic import ValidationError

from scopeplane.models import ToolCategory
from scopeplane.tools import (
    DnsxTool,
    FfufArgs,
    FfufTool,
    HttpxTool,
    KatanaTool,
    NmapTool,
    NucleiTool,
    SqlmapTool,
    SubfinderTool,
    build_default_registry,
    parse_json_lines,
    parse_nmap_xml,
)


def test_default_registry_names() -> None:
    registry = build_default_registry()
    assert registry.names() == [
        "dnsx",
        "ffuf",
        "httpx",
        "katana",
        "nmap",
        "nuclei",
        "sqlmap",
        "subfinder",
    ]
    assert registry.get("nmap") is not None
    assert registry.get("missing") is None


def test_tool_categories() -> None:
    assert SubfinderTool.category is ToolCategory.passive
    assert DnsxTool.category is ToolCategory.passive
    assert HttpxTool.category is ToolCategory.active
    assert NmapTool.category is ToolCategory.active
    assert KatanaTool.category is ToolCategory.active
    assert SqlmapTool.category is ToolCategory.exploit


def test_subfinder_command_and_validation() -> None:
    tool = SubfinderTool()
    args = tool.validate_args({"domain": "example.com"})
    assert tool.targets(args) == ["example.com"]
    assert tool.build_command(args) == ["subfinder", "-d", "example.com", "-silent"]
    with pytest.raises(ValidationError):
        tool.validate_args({"domain": "example.com; rm -rf /"})
    with pytest.raises(ValidationError):
        tool.validate_args({"domain": "example.com", "extra": True})


def test_dnsx_command_validation_and_parser() -> None:
    tool = DnsxTool()
    args = tool.validate_args({"domain": "example.com", "record_types": "A, cname"})
    assert tool.targets(args) == ["example.com"]
    assert tool.build_command(args) == [
        "dnsx",
        "-d",
        "example.com",
        "-silent",
        "-json",
        "-a",
        "-cname",
    ]
    parsed = tool.parse('{"host":"api.example.com","a":["192.0.2.10"]}\nnoise\n')
    assert parsed == [{"host": "api.example.com", "a": ["192.0.2.10"]}]
    with pytest.raises(ValidationError):
        tool.validate_args({"domain": "example.com", "record_types": "a,nope"})
    with pytest.raises(ValidationError):
        tool.validate_args({"domain": "example.com; id"})


def test_katana_command_validation_and_parser() -> None:
    tool = KatanaTool()
    args = tool.validate_args({"url": "https://app.example.com", "depth": 3, "js_crawl": True})
    assert tool.targets(args) == ["https://app.example.com"]
    assert tool.build_command(args) == [
        "katana",
        "-u",
        "https://app.example.com",
        "-silent",
        "-jsonl",
        "-d",
        "3",
        "-jc",
    ]
    default_args = tool.validate_args({"url": "https://app.example.com"})
    assert tool.build_command(default_args) == [
        "katana",
        "-u",
        "https://app.example.com",
        "-silent",
        "-jsonl",
        "-d",
        "2",
    ]
    assert tool.parse('{"request":{"endpoint":"https://app.example.com/"}}\n') == [
        {"request": {"endpoint": "https://app.example.com/"}}
    ]
    with pytest.raises(ValidationError):
        tool.validate_args({"url": "https://app.example.com", "depth": 9})
    with pytest.raises(ValidationError):
        tool.validate_args({"url": "ftp://app.example.com"})


def test_httpx_command_and_parser() -> None:
    tool = HttpxTool()
    args = tool.validate_args({"url": "https://app.example.com"})
    command = tool.build_command(args)
    assert command == [
        "httpx",
        "-u",
        "https://app.example.com",
        "-json",
        "-silent",
        "-status-code",
        "-title",
        "-tech-detect",
    ]
    parsed = tool.parse('{"status_code":200,"title":"App"}\nnot-json\n{"x":1}\n')
    assert parsed == [{"status_code": 200, "title": "App"}, {"x": 1}]


def test_nmap_command_ports_and_top_ports() -> None:
    tool = NmapTool()
    args = tool.validate_args({"target": "192.0.2.10", "ports": "80,443"})
    assert tool.build_command(args) == [
        "nmap",
        "-Pn",
        "-sV",
        "-p",
        "80,443",
        "-oX",
        "-",
        "192.0.2.10",
    ]
    args2 = tool.validate_args(
        {"target": "192.0.2.10", "top_ports": 100, "service_detection": False}
    )
    assert tool.build_command(args2) == [
        "nmap",
        "-Pn",
        "--top-ports",
        "100",
        "-oX",
        "-",
        "192.0.2.10",
    ]
    with pytest.raises(ValidationError):
        tool.validate_args({"target": "192.0.2.10; id"})
    with pytest.raises(ValidationError):
        tool.validate_args({"target": "192.0.2.10", "ports": "80;id"})


def test_nmap_xml_parser() -> None:
    xml = """<?xml version="1.0"?>
<nmaprun>
  <host>
    <address addr="192.0.2.10" addrtype="ipv4"/>
    <ports>
      <port protocol="tcp" portid="443">
        <state state="open"/>
        <service name="https" product="nginx" version="1.24"/>
      </port>
    </ports>
  </host>
</nmaprun>"""
    parsed = parse_nmap_xml(xml)
    assert parsed == [
        {
            "host": "192.0.2.10",
            "port": 443,
            "protocol": "tcp",
            "state": "open",
            "service": "https",
            "product": "nginx",
            "version": "1.24",
        }
    ]
    assert parse_nmap_xml("not xml") == []


def test_nuclei_validation_and_command() -> None:
    tool = NucleiTool()
    args = tool.validate_args(
        {"target": "https://app.example.com", "severity": "medium,HIGH", "tags": "cve,rce"}
    )
    command = tool.build_command(args)
    assert command[:4] == ["nuclei", "-u", "https://app.example.com", "-jsonl"]
    assert command[-2:] == ["-severity", "medium,high"] or "-severity" in command
    assert "-tags" in command
    with pytest.raises(ValidationError):
        tool.validate_args({"target": "https://app.example.com", "severity": "nope"})
    with pytest.raises(ValidationError):
        tool.validate_args({"target": "https://app.example.com", "tags": "a b"})


def test_ffuf_requires_fuzz_and_wordlist() -> None:
    tool = FfufTool()
    with pytest.raises(ValidationError):
        tool.validate_args({"url": "https://app.example.com/admin"})
    args = tool.validate_args(
        {"url": "https://app.example.com/FUZZ", "wordlist": "wordlists/common.txt"}
    )
    assert tool.targets(args) == ["https://app.example.com/FUZZ"]
    assert tool.build_command(args) == [
        "ffuf",
        "-u",
        "https://app.example.com/FUZZ",
        "-w",
        "wordlists/common.txt",
        "-mc",
        "200,204,301,302,307,401,403",
        "-s",
    ]
    args_without_wordlist = FfufArgs(url="https://app.example.com/FUZZ")
    with pytest.raises(ValueError):
        tool.build_command(args_without_wordlist)


def test_sqlmap_requires_query_string() -> None:
    tool = SqlmapTool()
    with pytest.raises(ValidationError):
        tool.validate_args({"url": "https://app.example.com/login"})
    args = tool.validate_args({"url": "https://app.example.com/item?id=1", "technique": "BEU"})
    command = tool.build_command(args)
    assert command == [
        "sqlmap",
        "-u",
        "https://app.example.com/item?id=1",
        "--batch",
        "--level",
        "1",
        "--risk",
        "1",
        "--technique",
        "BEU",
    ]
    with pytest.raises(ValidationError):
        tool.validate_args({"url": "https://app.example.com/item?id=1", "level": 9})


def test_parse_json_lines_ignores_noise() -> None:
    assert parse_json_lines('noise\n{"a": 1}\n[1, 2]\n{"b": 2}\n') == [{"a": 1}, {"b": 2}]
