"""Motion presets.

Every animation sits inside prefers-reduced-motion: no-preference. A reader who has asked for less motion gets the
static drawing. Nothing that carries meaning starts hidden: rows rise into place in turn, and a drawing that never
animates (a renderer that pauses SVG motion, or a screenshot taken before it runs) still shows every row in place.
Delays come from CSS custom properties set per element, so each drawing needs only its own style attributes.
"""

from __future__ import annotations

from .svg import fmt, motion

ANIMATIONS = ("none", "stagger-reveal", "draw-axis", "pulse-flow")
STAGGER_STEP = 0.28
HOP_SECONDS = 1.1

# Rows are never hidden at rest. The rise starts 10px low and settles in place; "both" holds that start during the
# row's delay, so rows wait their turn without ever being invisible.
REVEAL_CSS = motion(
    ".row{animation:rise .6s ease-out both;animation-delay:var(--d)}"
    "@keyframes rise{from{transform:translateY(10px)}to{transform:none}}"
)


def reveal_style(index: int) -> str:
    """Attribute that delays one row of a staggered reveal by its position."""
    return f'style="--d:{fmt(index * STAGGER_STEP, 2)}s"'


def draw_css() -> str:
    """Draws a path with pathLength="1" from nothing to its full length. The resting path is complete, so a drawing
    that never animates still shows its axis."""
    return motion(
        ".draw{stroke-dasharray:1;animation:draw 3.2s ease-out forwards}"
        "@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}"
    )


def flow_css(steps: int) -> str:
    """Lights each box in turn and sends a packet down each edge, in run order.

    The lit overlay and the packets are drawn hidden (opacity 0 as an attribute), so the static drawing is the plain
    one. The animation only ever changes opacity and transform, never the resting outline."""
    cycle = fmt(steps * HOP_SECONDS, 2)
    delay = fmt(HOP_SECONDS, 2)
    return motion(
        f".lit{{animation:lit {cycle}s ease-in-out infinite;animation-delay:calc(var(--i) * {delay}s)}}"
        f".packet{{animation:hop {cycle}s linear infinite;animation-delay:calc(var(--i) * {delay}s)}}"
        "@keyframes lit{0%,100%{opacity:0}4%,10%{opacity:1}}"
        "@keyframes hop{0%{opacity:0;transform:translateY(0)}5%{opacity:1}"
        "25%{opacity:1;transform:translateY(9px)}26%,100%{opacity:0;transform:translateY(9px)}}"
    )
