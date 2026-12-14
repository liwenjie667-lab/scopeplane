# Security Policy

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.x | Yes |
| < 0.1 | No |

## Reporting a vulnerability

If you find a security vulnerability in ScopePlane itself, report it privately:

1. Open a draft security advisory in the repository's **Security → Advisories** tab, or
2. Email `liwenjie667@gmail.com` with a description, reproduction steps, and affected version.

Please do not open a public issue for undisclosed vulnerabilities. You can expect an
initial response within a few days. Valid reports will be credited unless you prefer
to remain anonymous.

## Scope of this policy

This policy covers vulnerabilities in the ScopePlane codebase and its default
configuration, for example:

- scope-guard bypasses (out-of-scope targets executed or recorded)
- command argument injection or bypass of strict tool schemas
- approval-policy bypasses
- evidence validation bypasses (fabricated findings accepted without evidence)
- path traversal in session or evidence storage
- API key leakage through logs, transcripts, or reports

It does not cover vulnerabilities discovered in third-party targets using ScopePlane.
Those belong to the asset owner and the engagement's disclosure process.

## Operator responsibilities

- Use ScopePlane only for authorized engagements.
- Review the scope file and configuration before every run; start with `--dry-run`.
- Keep `provider.api_key_env` secrets in environment variables, not in YAML files.
- Treat `runs/` as sensitive engagement data; it contains command output and findings.
- AI-generated output can be incomplete or wrong. Verify findings manually.
