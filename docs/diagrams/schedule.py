# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Daily, weekly or monthly: daily runs collect, the delivery day sends the best."""

from kit import Canvas

TITLE = "Daily, weekly or monthly delivery"
DESC = (
    "Daily Scout runs once a day in every schedule. Daily, each run sends a digest. "
    "Weekly, the runs between delivery days collect relevant articles, and the first run "
    "on or after the delivery day sends the week's best; when the Monday run is missed, "
    "Tuesday's run delivers, so a missed run delays the digest instead of losing it. "
    "Monthly works the same way on the chosen day of the month."
)
SIZE = (960, 392)

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun", "Mon", "Tue"]
LEFT, RIGHT = 190, 944
STEP = (RIGHT - LEFT) / len(DAYS)

# Weekly lane, day by day: what the run did, and how many articles it collected.
WEEKLY = [
    ("deliver", 0),
    *[("collect", n) for n in (4, 2, 5, 3, 1, 2)],
    ("missed", 0),
    ("late", 0),
]


BAR = 2.6  # pixels of bar per collected article


def _bracket(c: Canvas, x1: float, x2: float, y: float, label: str) -> None:
    """A thin bracket under a stretch of days, with a note beneath it."""
    c.path(f"M{x1:g} {y - 6} V{y} H{x2:g} V{y - 6}", c.t.faint, 1.3, arrow=False)
    c.text((x1 + x2) / 2, y + 20, label, 12, 500, c.t.muted, "middle")


def _x(i: float) -> float:
    return LEFT + STEP * i + STEP / 2


def _deliver(c: Canvas, x: float, y: float, label: str, strong: bool = False) -> None:
    t = c.t
    r = 15 if strong else 12
    if strong:
        c.add(
            f'<circle cx="{x:g}" cy="{y:g}" r="{r + 6}" fill="{t.tint("cyan", 0.18)}"/>'
        )
    c.add(f'<circle cx="{x:g}" cy="{y:g}" r="{r}" fill="{t.accent("cyan")}"/>')
    c.icon("send", x - 0.5, y + 0.5, t.card, r * 1.15)
    c.text(
        x,
        y + r + 20,
        label,
        11.5,
        600 if strong else 500,
        t.text if strong else t.muted,
        "middle",
    )


def draw(c: Canvas) -> None:
    t = c.t
    for i, day in enumerate(DAYS):
        c.text(_x(i), 34, day.upper(), 11, 700, t.faint, "middle", spacing=1)

    # Daily lane -------------------------------------------------------------------
    c.panel(16, 52, 928, 104)
    c.text(36, 96, "Daily", 16, 650)
    c.text(36, 116, "a digest every run", 12, 400, t.muted)
    track = 96
    c.path(f"M{_x(0):g} {track} H{_x(8):g}", t.stroke, 2, arrow=False)
    for i in range(len(DAYS)):
        _deliver(c, _x(i), track, "digest")

    # Weekly lane ------------------------------------------------------------------
    c.panel(16, 172, 928, 180)
    c.text(36, 236, "Weekly", 16, 650)
    c.text(36, 256, "delivery_weekday:", 11.5, 500, t.faint, mono=True)
    c.text(36, 272, '"monday"', 11.5, 500, t.faint, mono=True)
    track = 256
    c.path(f"M{_x(0):g} {track} H{_x(8):g}", t.stroke, 2, arrow=False)
    total = 0
    for i, (kind, n) in enumerate(WEEKLY):
        x = _x(i)
        if kind == "deliver":
            _deliver(c, x, track, "digest")
        elif kind == "collect":
            total += n
            height = total * BAR
            c.rect(x - 14, track - 18 - height, 28, height, t.tint("amber", 0.35), r=5)
            c.add(f'<circle cx="{x:g}" cy="{track}" r="6" fill="{t.accent("amber")}"/>')
            c.text(x, track + 26, f"+{n}", 11.5, 600, t.accent("amber"), "middle")
        elif kind == "missed":
            c.add(
                f'<circle cx="{x:g}" cy="{track}" r="10" fill="{t.panel}" '
                f'stroke="{t.faint}" stroke-width="1.6" stroke-dasharray="3 3"/>'
            )
            c.text(x, track + 26, "no run", 11.5, 500, t.faint, "middle")
        else:
            c.rect(
                x - 14,
                track - 18 - total * BAR,
                28,
                total * BAR,
                t.tint("cyan", 0.3),
                r=5,
            )
            _deliver(c, x, track, "week's best", strong=True)
    _bracket(
        c,
        _x(1) - 24,
        _x(6) + 24,
        304,
        "relevant articles collected, waiting for delivery day",
    )
    _bracket(c, _x(7) - 24, _x(8) + 24, 304, "missed? the next run sends")

    c.text(
        480,
        380,
        "Monthly works the same way, on delivery_day. Run it once a day in every schedule.",
        12,
        400,
        t.muted,
        "middle",
    )
