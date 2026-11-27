# Dev newsletter look — design

**Goal:** Give Agentic Engineering Weekly and Indie SaaS Weekly a modern dev-newsletter
look while the four news digests keep their newspaper style, byte for byte.

## Approach

One template stays. `render.py` gains style profiles:

- `PROFILES = {"news": {...}, "dev": {...}}` holds palette, font stacks, and labels.
- `STYLES` maps `agentic-weekly` and `indie-saas-weekly` to `dev`; everything else is `news`.
- `templates/base.html` takes `$page_bg`, `$card_bg`, `$ink`, `$muted`, `$label_font`,
  `$body_font`, `$brief_label`, and a rendered `$masthead` block instead of hard-coded values.
- Render helpers take `profile=` (default `news`) beside the existing `accent=`.

The JSON schema does not change, so trigger prompts need no edits.

## Dev profile

- Palette: zinc greys on a white card (`#f4f4f5` page, `#ffffff` card, `#18181b` ink,
  `#3f3f46` body, `#71717a` muted, `#e4e4e7` rule). Accent stays per digest.
- System sans for everything; monospace stack for numbers and code.
- Masthead: left-aligned; wordmark left and date right on one row; 28px sans title;
  single hairline rule. ISO dates in `date_range` render as `Mar 23, 2026`.
- `In Brief` becomes `TL;DR`.
- Sections numbered `01  Setups`, the number in mono and accent.
- Headlines 18px sans; linked ones end with an accent `→`.
- A bullet starting `Try this:` (case-insensitive, optional bold markers) leaves the list
  and renders as a tinted callout under it, labelled `TRY THIS`.
- `` `backticks` `` become monospace chips; the chip content is HTML-escaped.
- What to Watch box and footer restyled with the profile palette.

## Constraints

- Email clients: inline styles only, no web fonts, table layout. Light-only stays.
- News output must not change. Golden renders captured before the change guard this.

## Testing

`tests/test_render.py`: profile selection, golden equality for news, Try-this extraction
(present, absent, casing, bold), code-chip escaping, date formatting, section numbering.
Visual check: before/after screenshots of both dev digests.
