"""Approval policy helpers."""

from __future__ import annotations

import shlex
from typing import Any

from .config import ApprovalSettings
from .tools import BaseTool


class ApprovalPolicy:
    """Decides which tool categories require explicit human approval."""

    def __init__(self, settings: ApprovalSettings) -> None:
        self.required_for = {item.strip().lower() for item in settings.required_for}

    def requires_approval(self, tool: BaseTool) -> bool:
        return tool.category.value.lower() in self.required_for

    @staticmethod
    def command_preview(tool: BaseTool, args: Any) -> str:
        return shlex.join(tool.build_command(args))
