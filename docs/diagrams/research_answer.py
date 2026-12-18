# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""How kb ask answers: plan, pick, count, then a sectioned, cited answer."""

from kit import Canvas

TITLE = "How a research answer is made"
DESC = (
    "A question goes through four steps. One small model call plans it: synonyms, the "
    "regions it compares and how recent it must be. Matching articles are picked, newest "
    "first, with a fair share for each region. Code counts the figures. The answer comes "
    "in sections, every sentence citing its articles, with figures counted by code and, "
    "when you ask what to do, suggestions labelled as inferences that cite what they "
    "rest on. Anything that cites nothing is dropped."
)
SIZE = (960, 584)

STEPS = [
    ("question", "violet", "Ask", ["one question, in", "your own words"]),
    (
        "search",
        "violet",
        "Plan",
        ["synonyms, regions and", "how recent, in one", "small model call"],
    ),
    (
        "target",
        "blue",
        "Pick",
        ["matching articles,", "newest first, a fair", "share per region"],
    ),
    ("bars", "cyan", "Count", ["figures counted", "by code, never by", "the model"]),
]
FIGURES = [("Europe", 10), ("North America", 6), ("Asia-Pacific", 3), ("Worldwide", 1)]


def _cited(c: Canvas, x: float, y: float, s: str, refs: list[str]) -> None:
    c.text(x, y, s, 12.5, 400)
    end = x + c.measure(s, 12.5) + 8
    for ref in refs:
        end += c.pill(end, y - 13, ref, "violet", 10) + 4


def draw(c: Canvas) -> None:
    t = c.t
    step_w, gap = 214, 24
    for i, (icon, accent, name, body) in enumerate(STEPS):
        x = 16 + i * (step_w + gap)
        c.card(x, 16, step_w, 134)
        c.chip(x + 16, 32, accent, icon, 36)
        c.text(x + 64, 47, f"STEP {i + 1}", 10.5, 700, t.faint, spacing=1)
        c.text(x + 64, 65, name, 16, 650)
        c.lines(x + 16, 96, body, room=step_w - 28)
        if i < 3:
            ax = x + step_w + 4
            c.path(f"M{ax:g} 83 H{ax + gap - 9:g}", "url(#flow)", 2.5)
    c.path("M480 150 V176", t.accent("cyan"), 2)

    # The answer -------------------------------------------------------------------
    c.panel(16, 180, 928, 364)
    c.text(
        36,
        210,
        '$ dailyscout kb ask "Where is AI in healthcare going, and what can I',
        12,
        500,
        t.muted,
        mono=True,
    )
    c.text(36, 228, 'apply in Europe?"', 12, 500, t.muted, mono=True)
    c.card(36, 244, 560, 280)
    c.text(56, 274, "Europe", 14, 700)
    _cited(c, 56, 298, "Hospitals pilot AI triage under the new rules.", ["3", "7"])
    _cited(c, 56, 320, "Regulators ask for human oversight of clinical AI.", ["4"])
    c.text(56, 352, "North America", 14, 700)
    _cited(c, 56, 376, "Ambient note-taking spreads across clinics.", ["2", "9"])

    c.rect(
        56, 398, 520, 108, t.tint("violet", 0.08 if t.name == "light" else 0.12), r=12
    )
    c.icon("lightbulb", 78, 422, t.accent("violet"), 20)
    c.text(
        96,
        427,
        "SUGGESTION · AN INFERENCE, NOT ADVICE",
        10.5,
        700,
        t.accent("violet"),
        spacing=0.8,
    )
    _cited(c, 76, 456, "Start with low-risk triage support, which the", [])
    _cited(c, 76, 476, "European pilots show is approved fastest.", ["3", "7"])

    c.card(616, 244, 308, 280)
    c.text(636, 274, "Figures", 14, 700)
    c.text(904, 274, "counted by code", 11, 500, t.faint, "end")
    for k, (area, n) in enumerate(FIGURES):
        y = 302 + k * 40
        c.text(636, y, area, 12, 500, t.muted)
        c.text(904, y, str(n), 12, 700, t.text, "end")
        c.rect(636, y + 8, 268, 8, t.panel, r=4)
        c.rect(636, y + 8, 268 * n / 10, 8, t.accent("cyan" if k else "blue"), r=4)
    c.text(636, 474, "Based on 20 articles.", 12, 500)
    c.text(636, 494, "No articles concern Sub-Saharan Africa.", 12, 400, t.muted)

    note = "Every sentence cites its articles; anything that cites none is dropped."
    width = c.measure(note, 12.5, 500) + 28
    c.icon("check", 480 - width / 2 + 9, 566, t.accent("green"), 18)
    c.text(480 - width / 2 + 26, 570.5, note, 12.5, 500, t.muted)
