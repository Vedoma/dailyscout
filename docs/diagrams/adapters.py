# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Adapters: the core asks registries by name; your package adds names (ADR-0010)."""

from kit import Canvas

TITLE = "Adapters and plugins"
DESC = (
    "The pipeline names no adapter. It asks four registries, for sources, language models, "
    "delivery and stores, for the names in your configuration. Built-ins register lazily, "
    "so a provider you do not use is never imported. Your own package adds a name through "
    "a Python entry point, without changing Daily Scout."
)
SIZE = (960, 470)

REGISTRIES = [
    (
        "rss",
        "violet",
        "Sources",
        "dailyscout.sources",
        ["rss", "hackernews", "x", "papers"],
    ),
    (
        "sparkle",
        "violet",
        "Language models",
        "dailyscout.llm",
        ["claude", "openai", "gemini", "litellm"],
    ),
    (
        "send",
        "cyan",
        "Delivery",
        "dailyscout.delivery",
        ["slack", "teams", "googlechat", "email"],
    ),
    ("database", "amber", "Stores", "dailyscout.stores", ["sqlite"]),
]
CONFIG = [
    "{",
    '  "source": ["rss", "papers"],',
    '  "llm_provider": "claude",',
    '  "delivery_platform": "slack"',
    "}",
]
ENTRY = [
    "[project.entry-points",
    ' ."dailyscout.llm"]',
    "mymodel =",
    '  "mypkg:MyAdapter"',
]


def draw(c: Canvas) -> None:
    t = c.t
    # The core ---------------------------------------------------------------------
    c.panel(16, 16, 248, 420, "Daily Scout core")
    c.card(32, 56, 216, 168)
    c.chip(48, 72, "violet", "plug", 36)
    c.text(96, 88, "pipeline.py", 14, 650, mono=True)
    c.text(96, 106, "names no adapter", 11.5, 400, t.muted)
    c.lines(
        48,
        146,
        [
            "Fetch, score, summarise",
            "and deliver, through the",
            "interface each adapter",
            "implements",
        ],
        room=184,
    )
    c.card(32, 240, 216, 180)
    c.text(48, 266, "config.json", 12, 650, t.muted, mono=True)
    for i, line in enumerate(CONFIG):
        c.text(48, 292 + i * 21, line, 10.5, 500, t.text, mono=True)

    # Registries -------------------------------------------------------------------
    c.panel(296, 16, 384, 420, "Registries · chosen by name")
    for i, (icon, accent, name, group, builtins) in enumerate(REGISTRIES):
        y = 56 + i * 94
        c.card(312, y, 352, 82)
        c.chip(328, y + 14, accent, icon, 30)
        c.text(370, y + 28, name, 14, 650)
        c.text(648, y + 28, group, 10.5, 500, t.faint, "end", mono=True)
        x = 328
        for label in builtins:
            x += c.pill(x, y + 48, label, accent, 11, mono=True) + 6
        c.rect(x, y + 48, 54, 23, t.card, t.faint, r=11.5, dash=True)
        c.text(x + 27, y + 63.5, "+ yours", 11, 500, t.muted, "middle")

    # Your package -----------------------------------------------------------------
    c.panel(712, 16, 232, 420, "Your package")
    c.card(728, 56, 200, 196)
    c.chip(744, 72, "green", "code", 36)
    c.text(792, 88, "pyproject.toml", 12.5, 650, mono=True)
    c.text(792, 106, "one entry point", 11.5, 400, t.muted)
    for i, line in enumerate(ENTRY):
        c.text(
            744,
            150 + i * 22,
            line,
            11,
            500,
            t.accent("green") if i == 2 else t.text,
            mono=True,
        )
    c.lines(
        744,
        290,
        [
            "Add a model provider, a",
            "delivery target, a source",
            "or a store, without",
            "touching the core.",
        ],
        room=180,
    )

    # Arrows last ------------------------------------------------------------------
    for i in range(4):
        y = 56 + i * 94 + 41
        c.link(248, 140, 306, y, t.accent("violet"), width=1.8)
        c.link(728, 154, 670, y, t.accent("green"), width=1.6, dash=True)
    c.text(
        480,
        460,
        "Built-ins load only when chosen: a provider you do not use is never imported.",
        12,
        400,
        t.muted,
        "middle",
    )
