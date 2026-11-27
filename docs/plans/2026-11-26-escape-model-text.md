# Escape Model Text Implementation Plan

> **For the implementing agent:** REQUIRED SUB-SKILL: Use ottopowers-gh:subagent-driven-development to implement this plan.

**Goal:** No model-written string reaches the email as raw HTML.

**Architecture:** One `_esc()` helper (HTML-escape, `quote=False`) applied at every interpolation
of model text: title, date_range, section, headline, bullets, summary, watch items, framing,
Try-this tips, source names, and the legacy string form of `sources_consulted`. `_code_chips`
escapes the whole string first, then wraps backtick spans. Source links reuse `_linkable` and
escape the href with `quote=True`; unlinkable sources render as plain-text spans.

**Tech Stack:** Python stdlib `html`, unittest.

Agents write plain text (no tags or entities in any example), so escaping removes no intended
markup. News output changes only where text contains `&`, `<` or `>`; goldens are regenerated
on purpose and the diff checked to be only those characters.

---

### Task 1: Escape model text

**Status:** completed

**Files:** Modify `render.py`, `tests/test_render.py`, `tests/fixtures/news_golden/*.html`

**Step 1:** Failing tests: `<b>`/`<a>` in title, date_range, section, headline, bullet, summary,
watch item, framing and tip render as `&lt;…`, in both profiles; a source with
`javascript:` or `"` in its URL is not linked and has no raw quote in `href`; a source name
with `<` is escaped; a backtick chip around `<x>` is escaped once, not twice.

**Step 2:** Implement; regenerate goldens; diff shows only `&` → `&amp;` style changes.

**Step 3:** Full suite passes; commit.
