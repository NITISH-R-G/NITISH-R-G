"""Privacy scan for generated output.

The default rules are generic: email addresses, local file paths, and access tokens. Personal patterns belong in a
profile's own "privacy" list, never in this package. Findings report the rule and the line number, never the
matched text, so the report cannot repeat what it was meant to catch.
"""

from __future__ import annotations

import re

DEFAULT_RULES = (
    ("email address", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("local file path", re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]|/(?:Users|home)/[A-Za-z0-9._-]+")),
    ("access token", re.compile(r"\b(?:ghp_|github_pat_|sk-ant-|sk-|AKIA)[A-Za-z0-9_-]{12,}")),
)


def scan(text: str, rules=()) -> list[tuple[str, int]]:
    """Returns (rule name, line number) for every line that matches a rule."""
    findings = []
    for number, line in enumerate(text.splitlines(), start=1):
        for name, pattern in (*DEFAULT_RULES, *rules):
            if pattern.search(line):
                findings.append((name, number))
    return findings
