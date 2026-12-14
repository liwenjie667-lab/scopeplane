"""Fail-closed scope matching for domains, wildcards, IPs and CIDR ranges."""

from __future__ import annotations

import ipaddress
from collections.abc import Iterable
from urllib.parse import urlsplit

from .models import ScopeDecision


def extract_host(target: str) -> str | None:
    """Extract a lowercase hostname or IP from a URL, host:port or bare host."""

    raw = target.strip()
    if not raw:
        return None
    candidate = raw if "://" in raw else f"//{raw}"
    try:
        parsed = urlsplit(candidate)
        host = parsed.hostname
    except ValueError:
        return None
    if not host:
        return None
    return host.lower().rstrip(".")


def _normalise_rule(rule: str) -> str:
    value = rule.strip().lower()
    if "://" in value:
        host = extract_host(value)
        return host or value.rstrip("/")
    return value.rstrip("/").rstrip(".")


def _match_rule(rule: str, host: str) -> bool:
    if rule.startswith("*."):
        suffix = rule[2:]
        return bool(suffix) and host.endswith(f".{suffix}")
    try:
        network = ipaddress.ip_network(rule, strict=False)
    except ValueError:
        network = None
    if network is not None:
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            return False
        return address in network
    return host == rule


class Scope:
    """An allow/deny scope definition.

    Matching semantics:
    * exact domains: ``example.com``
    * wildcard subdomains: ``*.example.com`` (does not include the apex)
    * IPs and CIDR ranges: ``192.0.2.10``, ``192.0.2.0/24``
    * deny rules always take precedence over allow rules
    * an empty allow list denies every target (fail closed)
    """

    def __init__(self, allow: Iterable[str], deny: Iterable[str] = ()) -> None:
        self.allow: list[str] = [_normalise_rule(rule) for rule in allow if rule and rule.strip()]
        self.deny: list[str] = [_normalise_rule(rule) for rule in deny if rule and rule.strip()]

    def validate(self, target: str) -> ScopeDecision:
        """Validate a single target against the scope."""

        if not target or not target.strip():
            return ScopeDecision(allowed=False, target=target, reason="target is empty")
        host = extract_host(target)
        if not host:
            return ScopeDecision(allowed=False, target=target, reason="unable to parse target host")

        for rule in self.deny:
            if _match_rule(rule, host):
                return ScopeDecision(
                    allowed=False,
                    target=target,
                    reason=f"target matches deny rule '{rule}'",
                    matched=rule,
                )

        if not self.allow:
            return ScopeDecision(
                allowed=False,
                target=target,
                reason="scope has no allow rules (default deny)",
            )

        for rule in self.allow:
            if _match_rule(rule, host):
                return ScopeDecision(
                    allowed=True,
                    target=target,
                    reason=f"matched allow rule '{rule}'",
                    matched=rule,
                )

        return ScopeDecision(
            allowed=False,
            target=target,
            reason="target is outside the configured allow list",
        )

    def allows(self, target: str) -> bool:
        return self.validate(target).allowed

    def to_dict(self) -> dict[str, list[str]]:
        return {"allow": list(self.allow), "deny": list(self.deny)}
