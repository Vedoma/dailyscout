# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""How news about a stake is told: mark, judge, check, then alert, digest or neither."""

from kit import Canvas

TITLE = "How news that affects your stakes reaches you"
DESC = (
    "You describe a stake: what it is and what it depends on. Every new article goes "
    "through three steps. While scoring, the model marks which stakes it may concern. It "
    "then judges the marked ones: how the stake is affected, and a quote. Code checks that "
    "the quote is in the article. A direct impact whose quote was found is an alert, sent "
    "at once, at most 3 in 24 hours. A possible or unconfirmed one opens the next digest. "
    "An article that came close but changes nothing is counted, with its reason. Every "
    "digest ends with what was checked, so silence means that Daily Scout did not run."
)
SIZE = (960, 560)

STEPS = [
    (
        "tag",
        "violet",
        "Mark",
        ["which stakes may each", "new article concern?", "Done while scoring."],
    ),
    (
        "sparkle",
        "blue",
        "Judge",
        ["how is the stake affected,", "how surely, and which", "sentence says so?"],
    ),
    (
        "shield",
        "cyan",
        "Check",
        ["code looks for that", "sentence in the article.", "Not there: unconfirmed."],
    ),
]
OUTCOMES = [
    (
        "alert",
        "rose",
        "An alert, now",
        ["Direct impact, quote found.", "At most 3 in 24 hours."],
    ),
    (
        "mail",
        "green",
        "Top of the next digest",
        ["Possible or unconfirmed,", "or over the limit."],
    ),
    (
        "search",
        "amber",
        "A near miss",
        ["Changes nothing for you.", "Counted, with the reason."],
    ),
]


def draw(c: Canvas) -> None:
    t = c.t
    # The stake ---------------------------------------------------------------------
    c.card(16, 16, 228, 176)
    c.chip(32, 32, "violet", "target", 36)
    c.text(80, 47, "YOUR STAKE", 10.5, 700, t.faint, spacing=1)
    c.text(80, 65, "Clinic app", 16, 650)
    c.lines(32, 98, ["launches next spring"], room=196)
    c.text(32, 126, "depends on", 11, 600, t.faint)
    x = 32
    x += c.pill(x, 138, "software rules", "violet", 11) + 6
    c.pill(x, 138, "payments", "violet", 11)

    # The three steps ---------------------------------------------------------------
    step_w, gap = 203, 32
    c.path("M249 104 H266", "url(#flow)", 2.5)
    for i, (icon, accent, name, body) in enumerate(STEPS):
        x = 271 + i * (step_w + gap)
        c.card(x, 16, step_w, 176)
        c.chip(x + 16, 32, accent, icon, 36)
        c.text(x + 64, 47, f"STEP {i + 1}", 10.5, 700, t.faint, spacing=1)
        c.text(x + 64, 65, name, 16, 650)
        c.lines(x + 16, 100, body, room=step_w - 28)
        c.text(
            x + 16,
            172,
            "your model" if i < 2 else "code, not a model",
            11,
            600,
            t.accent(accent),
        )
        if i < 2:
            ax = x + step_w + 5
            c.path(f"M{ax:g} 104 H{ax + gap - 14:g}", "url(#flow)", 2.5)

    # What you hear -----------------------------------------------------------------
    c.panel(16, 226, 928, 316, "What you hear")
    c.path("M842 196 V220", t.accent("cyan"), 2)
    for i, (icon, accent, name, body) in enumerate(OUTCOMES):
        x = 36 + i * 300
        c.card(x, 272, 288, 116)
        c.chip(x + 16, 288, accent, icon, 36)
        c.warn_if_wider(name, 15, 650, 208)
        c.text(x + 64, 311, name, 15, 650)
        c.lines(x + 16, 350, body, room=260)

    c.card(36, 408, 888, 114)
    c.chip(52, 424, "green", "check", 36)
    c.text(100, 447, "Every digest says what was checked", 15, 650)
    c.text(
        52,
        484,
        "Checked since 29 December, 07:00 UTC: 312 new articles from 44 of 46 sources,",
        12,
        500,
        t.muted,
        mono=True,
    )
    c.text(
        52,
        504,
        "in 24 runs. 3 came close to a stake. Did not answer: Example News, Example Journal.",
        12,
        500,
        t.muted,
        mono=True,
    )
