# Editorial Redesign — Design

**Goal:** Replace the generic card-based email look with an editorial, print-style design under a shared "Morningtide" nameplate, with a per-digest accent colour.

## Visual design

- **Page:** warm paper (`#efe9df` outer, `#fbf8f3` sheet), 640px max width, 40px gutters.
- **Masthead:** centered "MORNINGTIDE" kicker (sans, letterspaced, accent), Georgia 34px bold title, italic date, thick+thin double rule.
- **In Brief:** accent sans label, Georgia 17px bullets.
- **Stories:** no cards. Section label = sans small caps in accent with a hairline underneath; Georgia 21px headline; Georgia 16px bullets; stories within a section separated by a short hairline.
- **Framing Watch:** 2px accent left rule, small caps label, italic muted Georgia text. No yellow box.
- **Extra sections** (`this_week`, `what_to_watch`): tinted block (`#f3ede3`) with 3px accent top border.
- **Footer:** ink rule, "Sources Consulted" label, muted Georgia links underlined in the rule colour.
- **Palette:** ink `#1c1a17`, body `#33302b`, muted `#7a7368`, rule `#ddd5c7`.
- **Accents:** iran-daily `#8b2a1f`, global-weekly `#1f3a5f`, nyc-weekly `#2f5d3a`, agentic-weekly `#5b3a7a`, indie-saas-weekly `#a4521f`, daily-brief `#8a6a1f`; unknown templates fall back to ink.

## Architecture

- A single `templates/base.html` with a `$accent` placeholder. The six per-digest template files are deleted (they were byte-identical copies).
- `render.py` gains an `ACCENTS` dict keyed by template name. `render()` always loads `base.html` and passes the accent to the section renderers.
- The `--template <name>` CLI contract is unchanged, so the remote triggers need no edits. An unknown name renders with the default accent instead of raising `FileNotFoundError`.
- Table-based wrapper for Outlook/Gmail; `color-scheme: light only` meta so Apple Mail dark mode doesn't invert the paper.

## Preserved behaviour

- The `render_sources_consulted` recovery path (stringified JSON and non-dict items) is unchanged apart from styling.
- The JSON schema is unchanged.

## Testing

- Existing tests stay green (update any that assert old inline styles).
- New tests: each known template name gets its accent in the output; an unknown name falls back to the default accent; every template name used by the triggers renders without error; the old yellow framing box is gone, but the framing text is still present.
