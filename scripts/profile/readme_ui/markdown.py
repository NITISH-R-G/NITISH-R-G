"""Markdown and HTML fragments that survive GitHub's sanitiser.

Plain text is escaped before it enters Markdown, and HTML-escaped before it enters an HTML block. Links are limited to
https and in-page anchors. Every value that reaches an attribute is quoted, so one profile value cannot break out of
its tag.
"""

from __future__ import annotations

import re
from html import escape

ANCHOR_PATTERN = r"[a-z][a-z0-9-]{0,63}"
LOCAL_PATH_PATTERN = r"(?!/)(?!.*\.\.)[A-Za-z0-9._/-]{1,200}"
_ANCHOR = re.compile(ANCHOR_PATTERN)
_LOCAL_PATH = re.compile(LOCAL_PATH_PATTERN)
_INLINE = re.compile(r"([\\`*_\[\]<>|~&])")
_ORDERED_MARKER = re.compile(r"^(\d+)([.)])(?=\s|$)")
_BULLET_MARKER = re.compile(r"^([#+\-])(?=\s|$)")
_UNSAFE_URL = re.compile(r"[\s<>\"'`()\\]")


class MarkdownError(ValueError):
    """A value cannot be written safely into Markdown or HTML."""


def text(value) -> str:
    """Escapes plain text so the words render exactly as written.

    Only characters that can start or form Markdown syntax are escaped. Full stops, commas and brackets in ordinary
    sentences stay bare, which keeps the generated source readable.
    """
    out = _INLINE.sub(r"\\\1", " ".join(str(value).split()))
    out = _ORDERED_MARKER.sub(r"\1\\\2", out)
    return _BULLET_MARKER.sub(r"\\\1", out)


def html_text(value) -> str:
    """Escapes text for an HTML block, where Markdown is not interpreted."""
    return escape(" ".join(str(value).split()), quote=True)


def https(url) -> str:
    """Accepts https links without spaces, quotes, angle brackets or parentheses, and in-page anchors (#name)."""
    if not isinstance(url, str):
        raise MarkdownError("a link must be a string")
    if url.startswith("#"):
        if _ANCHOR.fullmatch(url[1:]):
            return url
        raise MarkdownError("not a valid in-page anchor: %r" % url[:60])
    if not url.startswith("https://") or len(url) > 300 or _UNSAFE_URL.search(url):
        raise MarkdownError("only https links without spaces, quotes, angle brackets or parentheses are "
                            "allowed (percent-encode parentheses): %r" % url[:60])
    return url


def source(src) -> str:
    """An image source: an https URL, or a relative path inside the repository."""
    if not isinstance(src, str):
        raise MarkdownError("an image source must be a string")
    if src.startswith("https://"):
        return https(src)
    if _LOCAL_PATH.fullmatch(src):
        return src
    raise MarkdownError("an image must be https or a relative path: %r" % src[:60])


def anchor(name: str) -> str:
    """An HTML anchor that in-page links can target."""
    if not _ANCHOR.fullmatch(name):
        raise MarkdownError("anchor names are lower-case words with hyphens: %r" % name)
    return '<a id="%s"></a>' % name


def link(label, url) -> str:
    """A Markdown link. The label is escaped; the URL is checked to be https."""
    return "[%s](%s)" % (text(label), https(url))


def html_link(label, url) -> str:
    return '<a href="%s">%s</a>' % (escape(https(url), quote=True), html_text(label))


def picture(light, dark=None, *, alt, width=None, href=None, still=None) -> str:
    """An image that follows the reader's colour scheme when a dark variant is given."""
    size = ' width="%d"' % int(width) if width else ""
    img = '<img src="%s"%s alt="%s">' % (escape(source(light), quote=True), size, html_text(alt))
    sources = "".join('<source media="(%s)" srcset="%s">' % (media, escape(source(path), quote=True))
                      for media, path in (("prefers-reduced-motion: reduce", still),
                                          ("prefers-color-scheme: dark", dark)) if path is not None)
    if sources:
        img = "<picture>" + sources + img + "</picture>"
    if href is not None:
        img = '<a href="%s">%s</a>' % (escape(https(href), quote=True), img)
    return img


def details(summary, body, *, open_=False) -> str:
    """A native disclosure. GitHub renders Markdown in the body when blank lines separate it from the tags."""
    attribute = " open" if open_ else ""
    return "<details%s>\n<summary>%s</summary>\n\n%s\n\n</details>" % (attribute, html_text(summary), body)


def table(headers, rows) -> str:
    lines = ["| %s |" % " | ".join(text(h) for h in headers), "| %s |" % " | ".join("---" for _ in headers)]
    for row in rows:
        lines.append("| %s |" % " | ".join(text(cell) for cell in row))
    return "\n".join(lines)


def fence(language: str, body: str) -> str:
    """A fenced code block. GitHub renders the stl language as an interactive 3D viewer."""
    if "```" in body:
        raise MarkdownError("content must not contain a code fence")
    if not body.endswith("\n"):
        body += "\n"
    return "```%s\n%s```" % (language, body)
