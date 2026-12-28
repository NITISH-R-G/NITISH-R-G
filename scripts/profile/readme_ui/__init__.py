"""readme-ui: compose GitHub profile READMEs from typed components.

Each component renders either to an outlined SVG drawing (text is drawn as paths, in two colour modes) or to
GitHub-safe Markdown and HTML. The same profile and the same font files always produce the same bytes.
"""

from ._version import __version__
from .build import Build, build, write_build, write_preview
from .errors import BuildError, FontError, LayoutError, PrivacyError, ReadmeUIError, ValidationError
from .profile import parse_profile, read_profile, resolve
from .registry import REGISTRY, Component, register
from . import components  # noqa: F401  (importing the package registers the component catalogue)

__all__ = [
    "Build", "BuildError", "Component", "FontError", "LayoutError", "PrivacyError", "REGISTRY", "ReadmeUIError",
    "ValidationError", "__version__", "build", "parse_profile", "read_profile", "register", "resolve", "write_build",
    "write_preview",
]
