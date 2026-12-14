from scopeplane.scope import Scope, extract_host, find_rule_problems


def test_extract_host_handles_urls_and_bare_hosts() -> None:
    assert extract_host("https://API.Example.COM./v1/users") == "api.example.com"
    assert extract_host("example.com:8443/path") == "example.com"
    assert extract_host("192.0.2.10") == "192.0.2.10"
    assert extract_host("") is None
    assert extract_host("http://") is None


def test_scope_allows_domains_wildcards_and_cidrs() -> None:
    scope = Scope(
        allow=["example.com", "*.example.com", "192.0.2.0/24"],
        deny=["admin.example.com"],
    )

    assert scope.allows("example.com")
    assert scope.allows("https://example.com/path")
    assert scope.allows("https://api.example.com:8443/v1")
    assert scope.allows("192.0.2.55")
    assert scope.allows("http://192.0.2.55:8080/")

    assert not scope.allows("https://admin.example.com")
    assert not scope.allows("https://example.com.evil.net")
    assert not scope.allows("https://admin.example.com.evil.net")
    assert not scope.allows("192.0.3.1")


def test_wildcard_does_not_include_apex() -> None:
    scope = Scope(allow=["*.example.com"])
    assert not scope.allows("example.com")
    assert scope.allows("a.example.com")
    assert scope.allows("deep.a.example.com")


def test_deny_rules_take_precedence() -> None:
    scope = Scope(allow=["*.example.com"], deny=["*.dev.example.com"])
    decision = scope.validate("https://x.dev.example.com")
    assert not decision.allowed
    assert decision.matched == "*.dev.example.com"
    assert "deny rule" in decision.reason


def test_empty_allow_list_denies_everything() -> None:
    scope = Scope(allow=[], deny=[])
    decision = scope.validate("example.com")
    assert not decision.allowed
    assert "default deny" in decision.reason


def test_invalid_targets_are_denied() -> None:
    scope = Scope(allow=["example.com"])
    assert not scope.validate("").allowed
    assert not scope.validate("http://").allowed


def test_url_rules_are_normalised() -> None:
    scope = Scope(allow=["https://app.example.com/login"])
    assert scope.allow == ["app.example.com"]
    assert scope.allows("https://app.example.com/other")
    assert not scope.allows("https://api.example.com")


def test_find_rule_problems_accepts_valid_rules() -> None:
    assert (
        find_rule_problems(
            [
                "example.com",
                "*.example.com",
                "192.0.2.10",
                "192.0.2.0/24",
                "https://app.example.com/login",
            ],
            ["admin.example.com"],
        )
        == []
    )


def test_find_rule_problems_flags_malformed_rules() -> None:
    problems = find_rule_problems(
        allow=["*.", "bad rule", "http://", "-x.example.com"],
        deny=["*"],
    )
    assert len(problems) == 5
    joined = "\n".join(problems)
    assert "wildcard must use a valid domain suffix" in joined
    assert "not a valid domain" in joined
    assert "must not start with '-'" in joined
    assert problems[-1].startswith("deny[0]")
    assert "wildcards are only supported as '*.example.com'" in joined
