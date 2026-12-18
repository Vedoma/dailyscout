# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The drawing kit behind every documentation diagram: a canvas and its primitives.

A diagram is a function that draws on a :class:`Canvas` with one :class:`Theme`, so
the light and the dark variant come from the same code and cannot drift apart.
"""

from __future__ import annotations

from xml.sax.saxutils import escape

from icons import ICONS
from themes import FONT, MONO, THEMES, Theme

__all__ = ["THEMES", "Canvas", "Theme", "text_width"]


# Average advance widths as a share of the font size, for laying out text.
_NARROW = set("iljtf.,:;'!|()[] ")
_WIDE = set("mwMW@%")


def text_width(s: str, size: float, weight: int = 400) -> float:
    """Roughly how wide ``s`` is drawn, in pixels; enough to size pills and spot overflow."""
    total = 0.0
    for ch in s:
        if ch in _NARROW:
            total += 0.3
        elif ch in _WIDE:
            total += 0.82
        elif ch.isupper() or ch.isdigit():
            total += 0.64 if ch.isupper() else 0.58
        else:
            total += 0.54
    return total * size * (1.05 if weight >= 600 else 1.0)


class Canvas:
    """One SVG drawing: collects elements and the markers they need, then renders."""

    def __init__(
        self, theme: Theme, width: int, height: int, title: str, desc: str
    ) -> None:
        self.t = theme
        self.width = width
        self.height = height
        self.title = title
        self.desc = desc
        self.parts: list[str] = []
        self.markers: dict[str, str] = {}
        self.warnings: list[str] = []

    def measure(self, s: str, size: float, weight: int = 400) -> float:
        return text_width(s, size, weight)

    def add(self, element: str) -> None:
        self.parts.append(element)

    def warn_if_wider(self, s: str, size: float, weight: int, room: float) -> None:
        if text_width(s, size, weight) > room:
            self.warnings.append(f"{self.title}: '{s}' may not fit in {room:.0f}px")

    def marker(self, colour: str) -> str:
        key = "ah" + colour.lstrip("#")
        self.markers[key] = (
            f'<marker id="{key}" viewBox="0 0 10 10" refX="7.5" refY="5" markerWidth="7" '
            f'markerHeight="7" orient="auto-start-reverse"><path d="M1 1 9 5 1 9z" '
            f'fill="{colour}"/></marker>'
        )
        return key

    def render(self) -> str:
        t = self.t
        accents = t.accents
        defs = [
            f'<filter id="shadow" x="-8%" y="-8%" width="116%" height="130%">'
            f'<feDropShadow dx="0" dy="2" stdDeviation="5" flood-color="{t.shadow}" '
            f'flood-opacity="{t.shadow_opacity}"/></filter>',
            f'<linearGradient id="flow" gradientUnits="userSpaceOnUse" x1="0" y1="0" '
            f'x2="{self.width}" y2="0">'
            f'<stop offset="0" stop-color="{accents["violet"]}"/>'
            f'<stop offset="0.55" stop-color="{accents["blue"]}"/>'
            f'<stop offset="1" stop-color="{accents["cyan"]}"/></linearGradient>',
            *self.markers.values(),
        ]
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" '
            f'height="{self.height}" viewBox="0 0 {self.width} {self.height}" role="img" '
            f'aria-labelledby="title desc" font-family="{FONT}">\n'
            f'<title id="title">{escape(self.title)}</title>\n'
            f'<desc id="desc">{escape(self.desc)}</desc>\n'
            f"<defs>{''.join(defs)}</defs>\n" + "\n".join(self.parts) + "\n</svg>\n"
        )

    # Primitives -----------------------------------------------------------------

    def text(
        self,
        x: float,
        y: float,
        s: str,
        size: float = 13,
        weight: int = 400,
        fill: str | None = None,
        anchor: str = "start",
        mono: bool = False,
        spacing: float = 0,
    ) -> None:
        family = f' font-family="{MONO}"' if mono else ""
        letter = f' letter-spacing="{spacing}"' if spacing else ""
        keep = ' xml:space="preserve"' if s != s.lstrip(" ") else ""
        self.add(
            f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" font-weight="{weight}" '
            f'fill="{fill or self.t.text}" text-anchor="{anchor}"{family}{letter}{keep}>'
            f"{escape(s)}</text>"
        )

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        fill: str,
        stroke: str | None = None,
        r: float = 14,
        shadow: bool = False,
        dash: bool = False,
        width: float = 1,
    ) -> None:
        extra = f' stroke="{stroke}" stroke-width="{width:g}"' if stroke else ""
        extra += ' stroke-dasharray="5 4"' if dash else ""
        extra += ' filter="url(#shadow)"' if shadow else ""
        self.add(
            f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r:g}" '
            f'fill="{fill}"{extra}/>'
        )

    def icon(
        self, name: str, cx: float, cy: float, colour: str, size: float = 20
    ) -> None:
        scale = size / 24
        self.add(
            f'<g transform="translate({cx - size / 2:g} {cy - size / 2:g}) scale({scale:g})" '
            f'fill="none" stroke="{colour}" stroke-width="1.9" stroke-linecap="round" '
            f'stroke-linejoin="round">{ICONS[name].replace("ACCENT", colour)}</g>'
        )

    def chip(
        self, x: float, y: float, accent: str, icon: str, size: float = 36
    ) -> None:
        """A tinted rounded square holding an icon in the accent colour."""
        self.rect(x, y, size, size, self.t.tint(accent), r=size * 0.3)
        self.icon(icon, x + size / 2, y + size / 2, self.t.accent(accent), size * 0.56)

    def pill(
        self,
        x: float,
        y: float,
        label: str,
        accent: str | None = None,
        size: float = 12,
        mono: bool = False,
        anchor: str = "start",
    ) -> float:
        """A rounded label; returns its width so pills can be laid out in a row."""
        t = self.t
        w = text_width(label, size, 500) * (1.12 if mono else 1) + 20
        h = size + 12
        x0 = {"middle": x - w / 2, "end": x - w}.get(anchor, x)
        fill = t.tint(accent) if accent else t.panel
        stroke = None if accent else t.stroke
        colour = t.accent(accent) if accent else t.muted
        self.rect(x0, y, w, h, fill, stroke, r=h / 2)
        self.text(
            x0 + w / 2,
            y + h / 2 + size * 0.36,
            label,
            size,
            500,
            colour,
            "middle",
            mono,
        )
        return w

    def panel(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        label: str | None = None,
        right: bool = False,
    ) -> None:
        """A quiet backdrop grouping related cards, with a small capitalised label."""
        self.rect(x, y, w, h, self.t.panel, self.t.panel_stroke, r=18)
        if label:
            lx, anchor = (x + w - 20, "end") if right else (x + 20, "start")
            self.text(
                lx, y + 30, label.upper(), 11, 700, self.t.faint, anchor, spacing=1.2
            )

    def card(self, x: float, y: float, w: float, h: float, dash: bool = False) -> None:
        self.rect(
            x, y, w, h, self.t.card, self.t.stroke, r=14, shadow=not dash, dash=dash
        )

    def path(
        self,
        d: str,
        colour: str,
        width: float = 2,
        arrow: bool = True,
        dash: bool = False,
        start: bool = False,
    ) -> None:
        end_marker = self.marker(colour.replace("url(#flow)", self.t.accent("cyan")))
        markers = f' marker-end="url(#{end_marker})"' if arrow else ""
        markers += f' marker-start="url(#{end_marker})"' if start else ""
        dashes = ' stroke-dasharray="6 5"' if dash else ""
        self.add(
            f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{width:g}" '
            f'stroke-linecap="round"{dashes}{markers}/>'
        )

    def link(
        self, x1: float, y1: float, x2: float, y2: float, colour: str, **kwargs: object
    ) -> None:
        """A smooth horizontal S-curve from one point to another."""
        mid = (x1 + x2) / 2
        self.path(
            f"M{x1:g} {y1:g} C{mid:g} {y1:g} {mid:g} {y2:g} {x2:g} {y2:g}",
            colour,
            **kwargs,
        )

    def lines(
        self,
        x: float,
        y: float,
        items: list[str],
        size: float = 12.5,
        gap: float = 18,
        room: float | None = None,
        fill: str | None = None,
    ) -> None:
        """Muted body lines under a title, one per item."""
        for i, s in enumerate(items):
            if room:
                self.warn_if_wider(s, size, 400, room)
            self.text(x, y + i * gap, s, size, 400, fill or self.t.muted)
