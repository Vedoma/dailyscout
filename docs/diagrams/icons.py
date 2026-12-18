# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""Line icons drawn for these diagrams on a 24-pixel grid.

Each is SVG markup stroked by its group; ``ACCENT`` is replaced by the icon's colour
where a part is filled. They are drawn here rather than taken from an icon set, so
the documentation carries no third-party artwork, and no platform's logo.
"""

ICONS: dict[str, str] = {
    "rss": (
        '<circle cx="6" cy="18" r="1.6" fill="ACCENT" stroke="none"/>'
        '<path d="M5 11a8 8 0 0 1 8 8M5 5a14 14 0 0 1 14 14"/>'
    ),
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="m4 7 8 6 8-6"/>',
    "video": (
        '<rect x="3" y="5" width="18" height="14" rx="3"/>'
        '<path d="M10.2 9.3v5.4l4.6-2.7z" fill="ACCENT"/>'
    ),
    "trending": '<path d="m3 17 6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    "post": (
        '<path d="M5 4h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-7l-5 4v-4H5a2 2 0 0 1-2-2V6'
        'a2 2 0 0 1 2-2z"/><path d="M8 9h8M8 12.5h5"/>'
    ),
    "paper": '<path d="M6 3h8l5 5v13H6z"/><path d="M14 3v5h5M9.5 13h6M9.5 17h6"/>',
    "download": '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    "target": (
        '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/>'
        '<circle cx="12" cy="12" r="1.3" fill="ACCENT" stroke="none"/>'
    ),
    "pen": '<path d="M4 20h4L19.5 8.5a2.1 2.1 0 0 0-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
    "send": '<path d="M21 3 10 14"/><path d="m21 3-6.5 18-4.5-7-7-4.5z"/>',
    "database": (
        '<ellipse cx="12" cy="6" rx="7" ry="3"/>'
        '<path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3"/>'
    ),
    "book": (
        '<path d="M4 19.5V5a2 2 0 0 1 2-2h14v15H6a2 2 0 0 0-2 2 2 2 0 0 0 2 2h14"/>'
        '<path d="M8.5 7.5h7"/>'
    ),
    "sparkle": (
        '<path d="m11 3 1.9 5.1L18 10l-5.1 1.9L11 17l-1.9-5.1L4 10l5.1-1.9z"/>'
        '<path d="m18.5 15 .8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/>'
    ),
    "chat": (
        '<path d="M4 5h16a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1h-9l-5 4v-4H4a1 1 0 0 1-1-1V6'
        'a1 1 0 0 1 1-1z"/>'
    ),
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.4-4.4"/>',
    "bars": '<path d="M5 20v-8M12 20V5M19 20v-5"/>',
    "shield": (
        '<path d="M12 3 20 6v6c0 4.6-3.4 8.3-8 9-4.6-.7-8-4.4-8-9V6z"/>'
        '<path d="m8.6 12 2.4 2.4 4.4-4.6"/>'
    ),
    "check": '<circle cx="12" cy="12" r="9"/><path d="m8 12.3 2.8 2.7L16.2 9.5"/>',
    "globe": (
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M3.5 12h17M12 3c2.6 2.7 2.6 15.3 0 18M12 3c-2.6 2.7-2.6 15.3 0 18"/>'
    ),
    "folder": (
        '<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H9l2 2h7.5A2.5 2.5 0 0 1 21 9.5v7a2.5 2.5 0 0 1'
        '-2.5 2.5h-13A2.5 2.5 0 0 1 3 16.5z"/>'
    ),
    "plug": '<path d="M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4"/>',
    "question": (
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M9.6 9.4a2.5 2.5 0 1 1 3.4 2.4c-.6.3-1 .8-1 1.5v.5"/>'
        '<circle cx="12" cy="16.8" r="1" fill="ACCENT" stroke="none"/>'
    ),
    "alert": (
        '<path d="M10.3 4.3 2.7 17.5A2 2 0 0 0 4.4 20.5h15.2a2 2 0 0 0 1.7-3L13.7 4.3'
        'a2 2 0 0 0-3.4 0z"/><path d="M12 9.5v4"/>'
        '<circle cx="12" cy="16.8" r="1" fill="ACCENT" stroke="none"/>'
    ),
    "calendar": '<rect x="4" y="5" width="16" height="15" rx="2.5"/><path d="M4 10h16M9 3v4M15 3v4"/>',
    "tag": (
        '<path d="M3.5 12.2V4.5a1 1 0 0 1 1-1h7.7l8.3 8.3a1.5 1.5 0 0 1 0 2.1l-6.4 6.4'
        'a1.5 1.5 0 0 1-2.1 0z"/><circle cx="8" cy="8" r="1.4" fill="ACCENT" stroke="none"/>'
    ),
    "building": (
        '<path d="M4 21V5.5L12 3v18M12 9h8v12M3 21h18M7.5 8h1.5M7.5 12h1.5M7.5 16h1.5'
        'M15.5 13h1.5M15.5 17h1.5"/>'
    ),
    "pin": (
        '<path d="M12 21s-7-6.1-7-11a7 7 0 0 1 14 0c0 4.9-7 11-7 11z"/>'
        '<circle cx="12" cy="10" r="2.5"/>'
    ),
    "layers": '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>',
    "code": '<path d="m8 7-5 5 5 5M16 7l5 5-5 5M13.5 4l-3 16"/>',
    "lightbulb": (
        '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.6 10.8c.6.5 1 1.2 1 2V16h5.2v-.2'
        'c0-.8.4-1.5 1-2A6 6 0 0 0 12 3z"/>'
    ),
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
}
