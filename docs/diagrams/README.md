# Diagrams

The README and the documentation site draw their diagrams from the Python in this
folder. Each diagram is written as a light and a dark SVG into
[`docs/mkdocs/assets/diagrams/`](../mkdocs/assets/diagrams/). Both files are committed,
so GitHub, PyPI and the site show them without a build step.

```bash
python3 docs/diagrams/build.py           # redraw every diagram after a change
python3 docs/diagrams/build.py --check   # what CI runs: fails if an SVG is out of date
```

The script uses the standard library only and needs no installation.

## Why SVG drawn from code

- **Sharp at any size, in both themes.** One drawing function per diagram renders
  both themes, so the light and dark files cannot drift apart.
- **Text stays text.** Labels are real `<text>`, so they can be found by search and
  read by screen readers. Every file carries a `<title>` and a `<desc>` that says
  what the diagram shows in a sentence or two (C6).
- **Reviewable.** A change to a diagram is a change to readable Python and a diff in
  plain SVG, never a binary image (C9).
- **No Mermaid.** It was considered and set aside for its look: diagrams here are
  laid out by hand, in the project's colours.

## Where each diagram appears

| Diagram | Shows | Used in |
| --- | --- | --- |
| `overview` | sources, the daily run, memory, knowledge base, digest | README, home, How it works |
| `schedule` | daily, weekly and monthly delivery, a missed run | How it works, Scheduled runs |
| `knowledge-base` | what `kb build` reads, extracts and writes | How it works, Knowledge base |
| `research-answer` | how `kb ask` plans, picks, counts and answers | README, Research assistant |
| `adapters` | registries, built-ins and entry points | How it works, the adapter guides |
| `safety` | the three checks on untrusted content | How it works, home |
| `stakes` | how news that affects a stake becomes an alert, a digest item or a near miss | README, How it works, Stakes and alerts |

## Showing a diagram

In the README, a `<picture>` element follows the reader's GitHub theme. Keep the
`<img>` fallback absolute, so the image also shows on PyPI:

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/mkdocs/assets/diagrams/overview-dark.svg">
  <img src="https://raw.githubusercontent.com/Vedoma/dailyscout/main/docs/mkdocs/assets/diagrams/overview.svg" alt="…">
</picture>
```

On the documentation site, Material for MkDocs shows one image or the other with
the `#only-light` and `#only-dark` suffixes:

```markdown
![How Daily Scout works](../assets/diagrams/overview.svg#only-light)
![How Daily Scout works](../assets/diagrams/overview-dark.svg#only-dark)
```

## Drawing conventions

- **Width:** 960 pixels. Keep text at 11 pixels or more, because a README image is
  scaled to the page.
- **Fonts:** system fonts only. An SVG shown as an image cannot load web fonts, so
  leave room for wider fallbacks. `build.py` warns when a label may not fit.
- **Colours:** come from the themes in `kit.py`. Violet, blue and cyan follow the
  logo's gradient, and the main flow arrows use it. Amber marks memory, green marks
  what you get, and rose marks untrusted content.
- **Icons:** drawn in `icons.py` on a 24-pixel grid. There are no platform logos and
  no third-party artwork.
- **Example content is generic:** no real organisation and no real headline.
