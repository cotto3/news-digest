# Dev Newsletter Look Implementation Plan

> **For the implementing agent:** REQUIRED SUB-SKILL: Use ottopowers-gh:subagent-driven-development to implement this plan.

**Goal:** Restyle Agentic and Indie weeklies as a modern dev newsletter; news digests unchanged.

**Architecture:** Style profiles in `render.py` (`PROFILES`, `STYLES`) feed `$variables` in the
single `templates/base.html`. Dev-only transforms (code chips, Try-this callout, date format,
section numbers) run only when the profile is `dev`. See `2026-11-26-dev-newsletter-look-design.md`.

**Tech Stack:** Python 3 stdlib (`string.Template`, `re`, `html`), unittest.

---

### Task 1: News golden guard

**Status:** completed

**Files:**
- Create: `tests/fixtures/news_sample.json`, `tests/fixtures/news_golden/*.html` (captured from pre-change code)
- Test: `tests/test_render.py`

**Step 1:** Add `NewsGoldenTests` that re-renders each golden's source/template pair and asserts
equality with the file. Golden names are `<source>--<template>.html`; source `news_sample`
lives in `tests/fixtures/`, others in `examples/`.

**Step 2:** Run `python3 -m unittest tests.test_render -v` — PASS (code unchanged).

### Task 2: Profiles and template variables

**Status:** completed

**Files:** Modify `render.py`, `templates/base.html`; Test `tests/test_render.py`

**Step 1: Failing tests**
- `render.profile_for("agentic-weekly")["name"] == "dev"`, same for `indie-saas-weekly`;
  `iran-daily` and unknown names give `news`.
- Rendering `examples/agentic-weekly.json` as `agentic-weekly` contains `TL;DR`, `#ffffff`,
  and not `Georgia`.

**Step 2:** Run — FAIL (`profile_for` missing).

**Step 3: Implement**
- `PROFILES["news"]` uses today's constants; `PROFILES["dev"]` the design palette, with
  `DEV_SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"`
  and `MONO = "ui-monospace,'SF Mono',Menlo,Consolas,monospace"`.
- `base.html`: replace hard-coded colours/fonts with variables; masthead becomes `$masthead`.
  `render_masthead(title, date_range, accent, profile)` returns the exact old markup for news.
- Thread `profile=` through `_list`, `render_stories`, `render_summary`,
  `render_extra_sections`, `render_sources_consulted`.

**Step 4:** Run — all PASS, including goldens.

**Step 5:** Commit `feat: style profiles with dev profile for tech weeklies`.

### Task 3: Dev transforms

**Status:** completed

**Files:** Modify `render.py`; Test `tests/test_render.py`

**Step 1: Failing tests**
- `_code_chips("use `a<b>`")` contains `<code` and `a&lt;b&gt;`; text without backticks unchanged.
- `_format_dates("Week of 2026-03-23") == "Week of Mar 23, 2026"`; `2026-13-40` left as is.
- Dev `render_stories` with bullets `["x", "Try this: do y"]` puts `do y` in a callout after
  `</ul>`, labelled `Try this`, and not inside an `<li>`. `**Try this:**` and `try THIS:` match.
  Without such a bullet, no callout.
- Dev sections are numbered `01`, `02` in order of first appearance.
- Dev linked headline contains `&rarr;`.
- News `render_stories` with a `Try this:` bullet keeps it as an `<li>` (no change).

**Step 2:** Run — FAIL.

**Step 3:** Implement `_code_chips`, `_format_dates`, `_tint`, `_split_try_this`, and dev
branches in `render_stories` / `render_masthead`; apply code chips to summary, bullets,
headlines and watch items for dev only.

**Step 4:** Run — PASS.

**Step 5:** Commit `feat: code chips, try-this callout, numbered sections for dev profile`.

### Task 4: Visual check and docs

**Status:** completed

- Render both dev examples, screenshot with `playwright-cli`, compare with the before shots.
- Update `CLAUDE.md` Key Files: profiles live in `STYLES`/`PROFILES`; agents may use backticks.
- Commit `docs: style profiles`.
