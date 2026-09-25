# Editorial Redesign Implementation Plan

> **For the implementing agent:** REQUIRED SUB-SKILL: Use ottopowers-gh:subagent-driven-development to implement this plan.

**Goal:** Restyle every digest email into an editorial "Morningtide" design with a per-digest accent colour.

**Architecture:** Collapse the six byte-identical per-digest templates into one `templates/base.html` with a `$accent` placeholder. `render.py` maps template name → accent in an `ACCENTS` dict, always loads `base.html`, and threads the accent into the section renderers. The `--template` CLI contract is unchanged, so the remote triggers need no edits.

**Tech Stack:** Python 3 stdlib (`string.Template`, `unittest`), inline-styled HTML email.

Design doc: `docs/plans/2026-09-24-editorial-redesign-design.md`.

Run all tests from the repo root: `python3 -m unittest tests.test_render -v`

---

### Task 1: Accent map and single base template

**Status:** complete
**Review base:** 4d7ed06cfa7ab53db54bf36c32561e1010f6d425

**Files:**
- Modify: `render.py` (add `ACCENTS`, `DEFAULT_ACCENT`; change `render()`)
- Modify: `templates/base.html` (add a `$accent` usage — temporary: masthead kicker only)
- Delete: `templates/{agentic-weekly,daily-brief,global-weekly,indie-saas-weekly,iran-daily,nyc-weekly}.html`
- Test: `tests/test_render.py`

**Step 1: Write the failing tests** — append to `tests/test_render.py` before `if __name__`:

```python
class RenderAccentTests(unittest.TestCase):
    DATA = {"title": "T", "date_range": "D", "summary": ["s"],
            "stories": [{"section": "S", "headline": "H", "bullets": ["b"]}],
            "sources_consulted": []}

    def test_each_known_template_uses_its_accent(self):
        for name, accent in render.ACCENTS.items():
            with self.subTest(name=name):
                self.assertIn(accent, render.render(name, self.DATA))

    def test_all_trigger_templates_have_accents(self):
        for name in ("iran-daily", "global-weekly", "nyc-weekly",
                     "agentic-weekly", "indie-saas-weekly", "daily-brief"):
            self.assertIn(name, render.ACCENTS)

    def test_unknown_template_falls_back_to_default_accent(self):
        html = render.render("no-such-digest", self.DATA)
        self.assertIn(render.DEFAULT_ACCENT, html)
        self.assertNotIn("$accent", html)
```

**Step 2: Run — expect FAIL** (`AttributeError: module 'render' has no attribute 'ACCENTS'`).

**Step 3: Implement.** In `render.py`, after imports:

```python
INK, BODY, MUTED, RULE = "#1c1a17", "#33302b", "#7a7368", "#ddd5c7"
SERIF = "Georgia,'Times New Roman',serif"
SANS = "-apple-system,'Helvetica Neue',Arial,sans-serif"

# Per-digest accent colour, keyed by --template name. Every digest shares
# templates/base.html; unknown names fall back to ink.
ACCENTS = {
    "iran-daily": "#8b2a1f",
    "global-weekly": "#1f3a5f",
    "nyc-weekly": "#2f5d3a",
    "agentic-weekly": "#5b3a7a",
    "indie-saas-weekly": "#a4521f",
    "daily-brief": "#8a6a1f",
}
DEFAULT_ACCENT = INK
```

Change `render()` to `accent = ACCENTS.get(template_name, DEFAULT_ACCENT)`, load `load_template("base")`, and pass `accent=accent` to `safe_substitute`. In `templates/base.html` add `<p style="color:$accent">Morningtide</p>` inside the masthead (Task 2 restyles it). `git rm` the six per-digest templates.

**Step 4: Run all tests — expect PASS.**

**Step 5: Commit** — `git commit -m "Share one base template with per-digest accent colours"`

---

### Task 2: Editorial styling

**Status:** complete
**Review base:** 91967811d79328e89a2fe9ba86eff1e444fe1831

**Files:**
- Modify: `templates/base.html` (full rewrite)
- Modify: `render.py` (`render_stories`, `render_summary`, `render_extra_sections`, `render_sources_consulted` styling; add `_label`, `_list` helpers)
- Test: `tests/test_render.py`

**Step 1: Write the failing tests:**

```python
class RenderEditorialStyleTests(unittest.TestCase):
    def test_email_is_light_only_and_table_based(self):
        html = render.render("global-weekly", RenderAccentTests.DATA)
        self.assertIn('name="color-scheme" content="light only"', html)
        self.assertIn('role="presentation"', html)
        self.assertIn("Morningtide", html)

    def test_framing_watch_uses_accent_rule_not_yellow_box(self):
        stories = [{"section": "S", "headline": "H", "bullets": ["b"],
                    "framing_watch": "RT emphasizes X"}]
        html = render.render_stories(stories, accent="#123456")
        self.assertNotIn("#fef9e7", html)
        self.assertIn("border-left:2px solid #123456", html)
        self.assertIn("RT emphasizes X", html)

    def test_stories_are_not_boxed_cards(self):
        html = render.render_stories([{"section": "S", "headline": "H", "bullets": ["b"]}])
        self.assertNotIn("border-radius", html)
        self.assertIn("Georgia", html)

    def test_extra_sections_are_table_rows_with_accent(self):
        html = render.render_extra_sections({"what_to_watch": ["x"]}, accent="#123456")
        self.assertTrue(html.startswith("<tr>"))
        self.assertIn("border-top:3px solid #123456", html)
```

**Step 2: Run — expect FAIL.**

**Step 3: Implement.** Copy the approved prototype verbatim:
- `templates/base.html` ← `/private/tmp/claude-501/-Users-christian-LocalCodingProjects-CodingProjects-news-digest/e435ba15-5f39-47c1-9692-689ae0280e18/scratchpad/proto/templates/base.html` (prototype renderer: `.../scratchpad/proto/render.py`), except the footer label text must read `Sources consulted` (CSS uppercases it; the existing end-to-end test asserts that exact casing).
- `render.py` renderers ← the prototype's `_label`, `_list`, `render_stories(stories, accent=DEFAULT_ACCENT)`, `render_summary(summary, accent=DEFAULT_ACCENT)`, `render_extra_sections(data, accent=DEFAULT_ACCENT)`, and the restyled link in `render_sources_consulted`. **Keep `render_sources_consulted`'s docstring and recovery logic untouched** — only the inline styles change.
- Stories: a section change emits an accent label with a `RULE` hairline; a repeat section emits a 48px hairline spacer; headline `<h2>` Georgia 21px; bullets via `_list`; framing watch = `border-left:2px solid {accent}` block with a small caps label and italic muted text.
- `render()` passes `accent` into `render_summary`, `render_stories`, `render_extra_sections`.

**Step 4: Run all tests — expect PASS.** Render every example and eyeball it:
`for t in global-weekly daily-brief agentic-weekly indie-saas-weekly; do python3 render.py --template $t --data examples/$t.json --output /tmp/$t.html; done`

**Step 5: Commit** — `git commit -m "Editorial redesign of digest emails"`

---

### Task 3: Docs

**Status:** in_progress
**Review base:** 6c2947da17e0ae85d5334380c9fb00f20f47596e

**Files:**
- Modify: `CLAUDE.md` (Key Files bullet for `templates/`)

Replace the `templates/*.html` bullet with: "`templates/base.html` — the single email template (Python `string.Template`). Every digest renders through it; per-digest accent colours live in `ACCENTS` in `render.py`. Add a digest by adding an `ACCENTS` entry, not a template file."

Commit — `git commit -m "docs: single base template + ACCENTS"`

## Deferred follow-ups

- Task 1 review: `examples/` has no fixture for `iran-daily` or `nyc-weekly`, so the CLI isn't exercised end-to-end for those two digests. Add example JSON if fixture parity matters.
