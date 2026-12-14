from scopeplane.config import ApprovalSettings
from scopeplane.policy import ApprovalPolicy
from scopeplane.tools import NmapTool, SqlmapTool


def test_default_policy_requires_approval_for_exploit_tools() -> None:
    policy = ApprovalPolicy(ApprovalSettings())
    assert policy.requires_approval(SqlmapTool())
    assert not policy.requires_approval(NmapTool())


def test_policy_respects_custom_categories() -> None:
    policy = ApprovalPolicy(ApprovalSettings(required_for=["active"]))
    assert policy.requires_approval(NmapTool())
    assert not policy.requires_approval(SqlmapTool())


def test_command_preview_quotes_arguments() -> None:
    tool = NmapTool()
    args = tool.validate_args({"target": "192.0.2.10", "ports": "80,443"})
    preview = ApprovalPolicy.command_preview(tool, args)
    assert "nmap" in preview
    assert "192.0.2.10" in preview
