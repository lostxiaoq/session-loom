"""Privacy-first automatic secret & home-path redactor for exports and handoffs."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

# Ordered from most specific structured keys to generic assignments.
_SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "PRIVATE_KEY",
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"
        ),
    ),
    ("ANTHROPIC_KEY", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{16,}\b")),
    ("OPENAI_KEY", re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_\-]{20,}\b")),
    ("GITHUB_TOKEN", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("GITHUB_PAT", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{24,}\b")),
    ("AWS_ACCESS_KEY", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GOOGLE_API_KEY", re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}\b")),
    ("SLACK_TOKEN", re.compile(r"\bxox[baprs]-[0-9A-Za-z\-]{16,}\b")),
    ("STRIPE_KEY", re.compile(r"\b(?:sk|rk)_(?:live|test)_[0-9A-Za-z]{20,}\b")),
    ("HF_TOKEN", re.compile(r"\bhf_[A-Za-z0-9]{20,}\b")),
    ("NPM_TOKEN", re.compile(r"\bnpm_[A-Za-z0-9]{24,}\b")),
    ("PYPI_TOKEN", re.compile(r"\bpypi-[A-Za-z0-9_\-]{32,}\b")),
    (
        "JWT",
        re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\b"),
    ),
    (
        "BEARER_TOKEN",
        re.compile(r"(?i)(Authorization\s*[:=]\s*Bearer\s+)[A-Za-z0-9._\-~+/=]{12,}"),
    ),
    (
        "BASIC_AUTH_URL",
        re.compile(r"(https?://[^/\s:@]+:)([^/\s@]{4,})@"),
    ),
    (
        "ENV_SECRET",
        re.compile(
            r"(?i)\b([A-Z0-9_]*(?:API_KEY|SECRET|TOKEN|PASSWORD|PASSWD|PRIVATE_KEY)[A-Z0-9_]*\s*=\s*['\"]?)([^\s'\"`]{8,})"
        ),
    ),
]


@dataclass(slots=True)
class RedactionResult:
    text: str
    redactions: int


def redact_text(text: str, *, anonymize_home: bool = True) -> RedactionResult:
    """Redact API keys, tokens, credentials, and optionally the local home directory."""
    if not text:
        return RedactionResult(text="", redactions=0)

    out = text
    count = 0

    for label, pattern in _SECRET_PATTERNS:
        if label in ("BEARER_TOKEN", "ENV_SECRET"):
            def _sub_group1(match: re.Match[str], _lbl: str = label) -> str:
                nonlocal count
                count += 1
                return f"{match.group(1)}[REDACTED:{_lbl}]"

            out = pattern.sub(_sub_group1, out)
        elif label == "BASIC_AUTH_URL":
            def _sub_basic(match: re.Match[str], _lbl: str = label) -> str:
                nonlocal count
                count += 1
                return f"{match.group(1)}[REDACTED:{_lbl}]@"

            out = pattern.sub(_sub_basic, out)
        else:
            def _sub_full(match: re.Match[str], _lbl: str = label) -> str:
                nonlocal count
                count += 1
                return f"[REDACTED:{_lbl}]"

            out = pattern.sub(_sub_full, out)

    if anonymize_home:
        home = os.path.expanduser("~")
        if home and len(home) > 3 and home in out:
            out = out.replace(home, "~")

    return RedactionResult(text=out, redactions=count)


def redact_str(text: str, *, anonymize_home: bool = True) -> str:
    return redact_text(text, anonymize_home=anonymize_home).text


def _mask_secret(raw: str) -> str:
    """Return a strictly masked preview that NEVER exposes the full credential."""
    s = raw.strip()
    if s.startswith("-----BEGIN "):
        return "-----BEGIN PRIVATE KEY-----***"
    if len(s) <= 10:
        return "***"
    head = s[:6] if len(s) >= 16 else s[:3]
    tail = s[-4:]
    return f"{head}***{tail}"


def scan_secrets(text: str) -> list[dict[str, str]]:
    """Scan text for all 16 credential families, returning strictly masked findings only."""
    if not text:
        return []
    findings: list[dict[str, str]] = []
    # Work on a copy replacing matches with placeholders so overlapping generic patterns
    # (like ENV_SECRET after ANTHROPIC_KEY) do not double-count the same secret.
    remaining = text
    for label, pattern in _SECRET_PATTERNS:
        for match in pattern.finditer(remaining):
            if label == "BEARER_TOKEN":
                val = match.group(0)[len(match.group(1)) :]
            elif label in ("ENV_SECRET", "BASIC_AUTH_URL"):
                val = match.group(2)
            else:
                val = match.group(0)
            if "[REDACTED:" in val:
                continue
            findings.append({"kind": label, "masked": _mask_secret(val)})
        if label in ("BEARER_TOKEN", "ENV_SECRET"):
            remaining = pattern.sub(lambda m, _l=label: f"{m.group(1)}[REDACTED:{_l}]", remaining)
        elif label == "BASIC_AUTH_URL":
            remaining = pattern.sub(lambda m, _l=label: f"{m.group(1)}[REDACTED:{_l}]@", remaining)
        else:
            remaining = pattern.sub(lambda _, _l=label: f"[REDACTED:{_l}]", remaining)
    return findings
