"""Errors raised on purpose by readme-ui. A validation error names the JSON pointer of every problem it finds."""

from __future__ import annotations

from dataclasses import dataclass


class ReadmeUIError(Exception):
    """Base class for errors this package raises deliberately."""


@dataclass(frozen=True)
class Issue:
    """One problem in a profile: a JSON pointer (such as /blocks/3/props/items) and what is wrong there."""

    pointer: str
    message: str

    def __str__(self) -> str:
        return "%s: %s" % (self.pointer or "/", self.message)


class ValidationError(ReadmeUIError):
    """The profile, or one of its blocks, is invalid. ``issues`` lists every problem found, not only the first."""

    def __init__(self, issues):
        self.issues = list(issues)
        super().__init__("\n".join(str(issue) for issue in self.issues) or "invalid profile")


class FontError(ReadmeUIError):
    """A font file is missing, fails its pinned hash, or carries no recognised licence."""


class LayoutError(ReadmeUIError):
    """Text cannot fit its box, or the font has no glyph for a character. Raised rather than drawing a wrong shape."""


class BuildError(ReadmeUIError):
    """The profile is valid but cannot be built, for example because the README exceeds its size budget."""


class PrivacyError(BuildError):
    """Generated output matched a privacy rule. Reports give the rule name and line only, never the matched text."""
