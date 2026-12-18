# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""The knowledge base: what it reads, what it extracts once, the pages it writes."""

from kit import Canvas

TITLE = "How the knowledge base is built"
DESC = (
    "kb build reads the articles Daily Scout delivered, and with kb_scope kept also the "
    "relevant ones the digest left out. Your model reads each article once and names its "
    "organisations, themes, topics and places, each with what the article says; code, "
    "not the model, puts each place in one of seven world areas. The result is linked "
    "Markdown pages per organisation, interest, topic, area and month, every statement "
    "citing its article. Your own notes are never touched."
)
SIZE = (960, 494)

KINDS = [
    ("building", "Organisations", "who acted"),
    ("layers", "Themes", "your profile's interests"),
    ("tag", "Topics", "what it is about"),
    ("pin", "Places", "where it happens"),
]
AREAS = [
    "Europe",
    "North America",
    "Latin America",
    "Asia-Pacific",
    "MENA",
    "Sub-Saharan Africa",
    "Worldwide",
]
FOLDERS = ["organisations/", "interests/", "topics/", "areas/", "months/"]


def draw(c: Canvas) -> None:
    t = c.t
    # What it reads ----------------------------------------------------------------
    c.panel(16, 16, 232, 462, "What it reads")
    c.card(32, 56, 200, 150)
    c.chip(48, 72, "cyan", "send", 36)
    c.text(48, 136, "Delivered", 15, 650)
    c.lines(48, 158, ["every article a digest", "has sent"], room=170)
    c.card(32, 222, 200, 176)
    c.chip(48, 238, "amber", "database", 36)
    c.text(48, 302, "Kept", 15, 650)
    c.lines(48, 324, ["relevant, but left out", "of the digest"], room=170)
    c.pill(48, 362, 'kb_scope: "kept"', "amber", 11, mono=True)
    c.text(132, 456, "each article read once", 11.5, 500, t.faint, "middle")

    # Extract once -----------------------------------------------------------------
    c.panel(272, 16, 320, 462, "Extracted once")
    c.card(288, 56, 288, 262)
    c.chip(304, 72, "violet", "sparkle", 36)
    c.text(352, 88, "Your model reads it", 14, 650)
    c.text(352, 106, "names, each with a statement", 11.5, 400, t.muted)
    for i, (icon, name, sub) in enumerate(KINDS):
        y = 132 + i * 44
        c.rect(304, y, 256, 36, t.panel, r=10)
        c.icon(icon, 324, y + 18, t.accent("violet"), 18)
        c.text(342, y + 23, name, 13, 600)
        c.text(548, y + 23, sub, 11.5, 400, t.muted, "end")
    c.path("M432 318 V338", t.accent("blue"), 2)
    c.card(288, 342, 288, 126)
    c.icon("globe", 312, 366, t.accent("blue"), 20)
    c.text(332, 371, "Areas, by code", 13.5, 650)
    c.text(560, 371, "not the model", 11.5, 400, t.muted, "end")
    x, y = 304, 386
    for area in AREAS:
        if x + c.measure(area, 10.5, 500) + 20 > 562:
            x, y = 304, y + 25
        x += c.pill(x, y, area, "blue", 10.5) + 6

    # Pages ------------------------------------------------------------------------
    c.panel(616, 16, 328, 462, "Linked pages")
    c.card(632, 56, 296, 150)
    for i, folder in enumerate(FOLDERS):
        y = 82 + i * 24
        c.icon("folder", 658, y - 4, t.accent("green"), 16)
        c.text(674, y + 1, folder, 12.5, 500, t.text, mono=True)

    c.card(632, 222, 296, 176)
    c.text(652, 252, "# Telemedicine", 14, 700, mono=True)
    c.text(652, 272, "a topic page", 11, 500, t.faint)
    sentences = [
        ("Remote check-ups for pets", "spread across clinic groups.", "1"),
        ("A regulator sets rules for", "video consultations.", "2"),
    ]
    for k, (first, second, ref) in enumerate(sentences):
        y = 302 + k * 46
        c.rect(652, y - 12, 3, 34, t.accent("green"), r=1.5)
        c.text(664, y, first, 12.5, 400)
        c.text(664, y + 17, second, 12.5, 400)
        c.pill(912, y - 6, f"[{ref}] source", "green", 10.5, anchor="end")
    c.text(780, 456, "your notes/ are never touched", 11.5, 500, t.faint, "middle")

    # Arrows last, so no panel covers them.
    c.path("M232 131 H284", t.accent("violet"), 2)
    c.path("M232 300 H284", t.accent("violet"), 2)
    c.path(
        "M576 187 H604 Q612 187 612 195 V292 Q612 300 620 300 H628", "url(#flow)", 2.5
    )
