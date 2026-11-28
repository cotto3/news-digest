# Weekly Digest Designs Implementation Plan

> **For the implementing agent:** REQUIRED SUB-SKILL: Use ottopowers-gh:subagent-driven-development to implement this plan.

**Goal:** Give Global Weekly and NYC Weekly distinct visual identities while preserving their content.

**Architecture:** Render both editions through the existing email template. Add named profiles for these weeklies and style their shared render paths through those profiles. Preserve byte-for-byte output for the other digest templates.

**Tech Stack:** Python standard library, unittest, HTML email tables and inline CSS.

### Task 1: Style both weekly editions

**Status:** in_progress

**Review base:** 5d3187641e228cebe6c7dad403c04098d2b99a40

**Files:** `render.py`, `tests/test_render.py`, and the three affected Global and NYC goldens in `tests/fixtures/news_golden/`. Adjust `templates/base.html` only if needed while preserving other output.

1. Add focused assertions for the navy Global masthead, green NYC section bars, linked headline styling, and exact visible content and link order across profiles. Run those tests to establish the failing baseline.
2. Introduce separate profiles with an email-safe navy serif masthead and a cream and forest-green NYC design with left-aligned sans-serif masthead and compact section bars. Underline each linked headline in these two editions. Keep the escaped model-written copy, source URL handling, section order, and date text unchanged.
3. Regenerate only Global and NYC goldens for the changed output. Run `python3 -m unittest discover -s tests -v` and `git diff --check`. Check that legacy Goldens and Dev rendering still pass.
4. Commit the scoped changes. The controller will render the two archived preview JSON files and inspect desktop and narrow browser previews.
