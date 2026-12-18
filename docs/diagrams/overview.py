# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""How Daily Scout works: sources, the daily run, what it remembers and reports."""

from kit import Canvas

TITLE = "How Daily Scout works"
DESC = (
    "Six kinds of source feed one daily run, which fetches, scores each article for your "
    "reader, summarises the best and delivers them. Everything delivered or kept is "
    "remembered, so nothing repeats, and becomes a knowledge base you can ask. The digest "
    "goes to Slack, Teams, Google Chat or email, daily, weekly or monthly."
)
SIZE = (960, 652)

SOURCES = [
    ("rss", "RSS feeds", "bundled & yours"),
    ("mail", "Newsletters", "Substack, blogs"),
    ("video", "YouTube", "channels"),
    ("trending", "Hacker News", "top stories"),
    ("post", "X", "official API"),
    ("paper", "Papers", "arXiv, bioRxiv…"),
]

STEPS = [
    (
        "download",
        "violet",
        "Fetch",
        ["Reads every source", "within your time window,", "duplicates removed"],
    ),
    (
        "target",
        "violet",
        "Score",
        ["Your model judges each", "article for your reader,", "0 to 10"],
    ),
    (
        "pen",
        "blue",
        "Summarise",
        ["2–3 sentences for the", "best, from the article's", "own text"],
    ),
    (
        "send",
        "cyan",
        "Deliver",
        ["The top stories, each", "linked to its source,", "never sent twice"],
    ),
]


def draw(c: Canvas) -> None:
    t = c.t
    # Sources --------------------------------------------------------------------
    c.panel(16, 16, 928, 140, "Sources")
    card_w, gap, top = 139.3, 12, 54
    for i, (icon, name, sub) in enumerate(SOURCES):
        x = 32 + i * (card_w + gap)
        c.card(x, top, card_w, 84)
        c.chip(x + 12, top + 12, "violet" if i < 3 else "blue", icon, 26)
        c.text(x + 12, top + 57, name, 14, 600)
        c.warn_if_wider(name, 14, 600, card_w - 24)
        c.text(x + 12, top + 74, sub, 12, 400, t.muted)
        c.warn_if_wider(sub, 12, 400, card_w - 20)

    # The run ----------------------------------------------------------------------
    c.panel(16, 180, 928, 196, "Every run · once a day", right=True)
    step_w, step_gap, step_top = 206, 24, 220
    bus = 168
    first = 32 + card_w / 2
    last = 32 + 5 * (card_w + gap) + card_w / 2
    for i in range(6):
        x = 32 + i * (card_w + gap) + card_w / 2
        c.path(f"M{x:g} {top + 84} V{bus}", t.faint, 1.5, arrow=False)
    c.path(f"M{first:g} {bus} H{last:g}", t.faint, 1.5, arrow=False)
    fetch_x = 32 + step_w / 2
    c.path(f"M{fetch_x:g} {bus} V{step_top - 4}", t.accent("violet"), 2)

    for i, (icon, accent, name, body) in enumerate(STEPS):
        x = 32 + i * (step_w + step_gap)
        c.card(x, step_top, step_w, 136)
        c.chip(x + 16, step_top + 16, accent, icon, 38)
        c.text(x + 66, step_top + 33, f"STEP {i + 1}", 10.5, 700, t.faint, spacing=1)
        c.text(x + 66, step_top + 51, name, 16, 650)
        c.lines(x + 16, step_top + 84, body, room=step_w - 28)
        if i < 3:
            ax = x + step_w + 3
            c.path(f"M{ax:g} {step_top + 70} H{ax + step_gap - 8:g}", "url(#flow)", 2.5)

    # Remembers and learns ---------------------------------------------------------
    c.panel(16, 396, 452, 240, "Remembers and learns", right=True)
    score_x = 32 + step_w * 1.5 + step_gap
    c.path(
        f"M{score_x:g} 358 V378 Q{score_x:g} 386 {score_x - 8:g} 386 H126 Q118 386 118 394 V430",
        t.accent("amber"),
        2,
        dash=True,
    )
    c.text(score_x + 10, 392, "delivered and kept", 11.5, 500, t.muted)
    c.card(36, 434, 164, 182)
    c.chip(52, 450, "amber", "database", 38)
    c.text(52, 514, "History", 16, 650)
    c.lines(
        52, 540, ["Nothing repeats", "Text kept a year", "Reports and cost"], room=140
    )
    c.pill(52, 584, "SQLite, on your machine", None, 10.5)

    c.path("M206 525 H242", t.accent("amber"), 2)
    c.card(248, 434, 200, 182)
    c.chip(264, 450, "green", "book", 38)
    c.text(312, 466, "Knowledge base", 15, 650)
    c.text(312, 484, "kb build", 11.5, 500, t.faint, mono=True)
    for j, label in enumerate(
        ["linked pages", "kb ask", "kb trends", "MCP for agents"]
    ):
        c.pill(264, 500 + j * 28, label, "green", 11.5, mono=label.startswith("kb"))

    # Reports back -----------------------------------------------------------------
    c.panel(492, 396, 452, 240, "Reports back")
    deliver_x = 32 + 3 * (step_w + step_gap) + step_w / 2
    c.path(f"M{deliver_x:g} 358 V430", t.accent("cyan"), 2)
    c.card(512, 434, 412, 130)
    c.text(530, 456, "YOUR DIGEST · 8 STORIES", 10.5, 700, t.faint, spacing=1)
    entries = [
        (
            "New guidance on AI in clinical software",
            "What it asks of makers, and by when.",
        ),
        (
            "Remote check-ups for pets gain ground",
            "Three clinic groups report wider use.",
        ),
    ]
    for k, (headline, summary) in enumerate(entries):
        y = 482 + k * 40
        c.rect(530, y - 12, 3, 30, t.accent("cyan"), r=1.5)
        c.text(542, y, headline, 13, 600)
        c.text(542, y + 17, summary, 12, 400, t.muted)
        c.pill(908, y - 12, "source", "cyan", 10.5, anchor="end")
    x = 512
    for label in ["Slack", "Teams", "Google Chat", "Email"]:
        x += c.pill(x, 578, label, None, 11.5) + 8
    c.text(924, 595, "daily · weekly · monthly", 12, 500, t.muted, "end")
