# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Colours and fonts for the diagrams: one light theme, one dark theme.

Violet, blue and cyan follow the logo's gradient; amber marks memory, green what the
reader gets, rose untrusted content. Each dark accent is lightened to keep contrast.
"""

from __future__ import annotations

from dataclasses import dataclass, field

FONT = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
MONO = "'JetBrains Mono', SFMono-Regular, Menlo, Consolas, monospace"


def _mix(a: str, b: str, amount: float) -> str:
    """Blend colour ``a`` into ``b``: 0 gives ``b``, 1 gives ``a``."""
    pa = [int(a[i : i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(
        f"{round(x * amount + y * (1 - amount)):02X}" for x, y in zip(pa, pb)
    )


@dataclass(frozen=True)
class Theme:
    name: str
    text: str
    muted: str
    faint: str
    card: str
    stroke: str
    panel: str
    panel_stroke: str
    shadow: str
    shadow_opacity: float
    tint_amount: float
    accents: dict[str, str] = field(default_factory=dict)

    def accent(self, name: str) -> str:
        return self.accents[name]

    def tint(self, name: str, amount: float | None = None) -> str:
        return _mix(self.accents[name], self.card, amount or self.tint_amount)


LIGHT = Theme(
    name="light",
    text="#1A1D3A",
    muted="#596180",
    faint="#8A91AB",
    card="#FFFFFF",
    stroke="#E2E5EF",
    panel="#F6F7FB",
    panel_stroke="#E8EAF2",
    shadow="#1A1D3A",
    shadow_opacity=0.07,
    tint_amount=0.11,
    accents={
        "violet": "#6B46E5",
        "blue": "#2A78D6",
        "cyan": "#0A9AB0",
        "amber": "#C27406",
        "green": "#0E9566",
        "rose": "#D92D55",
    },
)

DARK = Theme(
    name="dark",
    text="#ECEEFB",
    muted="#A6ADC9",
    faint="#757D9B",
    card="#1B2035",
    stroke="#2F3756",
    panel="#141829",
    panel_stroke="#252B44",
    shadow="#000000",
    shadow_opacity=0.35,
    tint_amount=0.2,
    accents={
        "violet": "#A48BFF",
        "blue": "#62A9F5",
        "cyan": "#32D3E5",
        "amber": "#F4B544",
        "green": "#43D29B",
        "rose": "#FF7D95",
    },
)

THEMES = (LIGHT, DARK)
